"""Each refmap release's manifest, `pins/<release>.json`, and organism list,
`pins/<release>-organisms.json`, both shipped with the package; fetching a pinned release and
checking a data folder against it.

A release is that PANTHER release's classification files on `data.pantherdb.org`, as one tarball,
and its `stats`. Its manifest pins both by URL, size and sha256, and lists every file as laid out
in the data folder, under `refmap/<release>/`, in `core/manifest.py`'s format. Every function acts
on one release, the default release unless another is named, and never on another's files.

- **build** writes a release's manifest and organism list from its tarball and `stats`, reading
  the tarball once as a stream, without unpacking it. It checks that `stats` and the tarball agree,
  file by file and count by count, and that every organism's code can be a file name on every
  platform. It writes nothing if any check fails. The same inputs give the same bytes. It's how a
  release is pinned, so it takes a release that isn't pinned yet.
- **fetch** downloads the tarball and `stats`, or takes local copies, checks each against its pin,
  and saves each classification file under its organism's code. A member's name is never used as
  a path. It does nothing when the folder already matches, and writes nothing under
  `refmap/<release>/` if anything fails.
- **build_classification_json** (`refmap data build-json`) writes each organism's whole
  classification file as gzipped JSON, `refmap/<release>/classification_json/<code>.json.gz`, for
  the API to send as it is. It's run separately, on any machine with the data, such as the HPC
  system, and the folder copied beside `panther_classification/`. It's derived from the pinned
  files, so the manifest doesn't list it, and the same file gives the same bytes.
- **verify** checks a data folder against a release's manifest.
"""

import gzip
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
import urllib.parse
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import batched
from pathlib import Path, PurePosixPath
from typing import IO, cast

from panther_engine.core.data import data_root
from panther_engine.core.download import download
from panther_engine.core.manifest import (
    CHUNK,
    HashingReader,
    Mismatches,
    checksums,
    read_manifest,
    sha256_file,
    verify,
)
from panther_engine.refmap.mapping import classification_json_file, classification_mappings
from panther_engine.refmap.organisms import (
    CLASSIFICATION,
    CODE,
    DEFAULT_RELEASE,
    STATS,
    check_release,
    code_of,
    folder,
    manifest_path,
    organism_codes,
    organisms_path,
    read_organisms,
)

# The default release's manifest, for callers that don't name a release.
MANIFEST = manifest_path(DEFAULT_RELEASE)
# A name the tarball's one folder may have. Its name differs between releases: release 19's is
# `panther_classifications`, and release 20's `panther_classification`, as the published folder,
# and the data folder's, are.
TARBALL_FOLDER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
WINDOWS_DEVICES = frozenset(
    {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(10)), *(f"LPT{n}" for n in range(10))}
)
# A line whose second tab field is exactly NOHIT, as `split /\t/` would give it.
NOHIT_LINE = re.compile(rb"^[^\t\n]*\tNOHIT(?=\t|$)", re.MULTILINE)
# How many problems an error names.
LISTED = 20
# Mappings serialised at a time, and the gzip level, for the classification JSON.
JSON_BATCH = 10_000
JSON_GZIP_LEVEL = 6
JSON_MODE = 0o644


class RefmapDataError(Exception):
    """The refmap data can't be pinned, fetched or verified."""


@dataclass(frozen=True)
class Pin:
    url: str
    sha256: str
    size: int

    def to_json(self) -> dict[str, object]:
        return {"url": self.url, "sha256": self.sha256, "bytes": self.size}


@dataclass(frozen=True)
class StatsLine:
    """One organism in `stats`: its long name, its genes, and those with a PANTHER ID."""

    long_name: str
    genes: int
    genes_with_panther_id: int


def joined(problems: list[str]) -> str:
    listed = "; ".join(problems[:LISTED])
    if len(problems) > LISTED:
        listed += f"; and {len(problems) - LISTED:,} more"
    return listed


def pin_of(manifest: Mapping[str, object], name: str) -> Pin:
    value = manifest.get(name)
    if not isinstance(value, dict):
        raise RefmapDataError(f"the manifest has no {name}")
    fields = cast(dict[str, object], value)
    url, sha256, size = fields.get("url"), fields.get("sha256"), fields.get("bytes")
    if not (isinstance(url, str) and isinstance(sha256, str) and isinstance(size, int)):
        raise RefmapDataError(f"the manifest's {name} needs a url, sha256 and bytes")
    return Pin(url, sha256, size)


def read_stats(path: Path) -> tuple[list[StatsLine], list[str]]:
    """`stats`'s organisms, in its order, and a problem for each line that can't be read."""
    entries: list[StatsLine] = []
    problems: list[str] = []
    text = path.read_bytes().decode("utf-8", errors="replace")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    for number, line in enumerate(lines, 1):
        fields = line.split("\t")
        counts = fields[1:]
        if (
            len(fields) != 3
            or not fields[0]
            or not all(c.isascii() and c.isdigit() for c in counts)
        ):
            problems.append(f"{path.name} line {number} isn't a long name and two counts: {line!r}")
            continue
        entries.append(StatsLine(fields[0], int(fields[1]), int(fields[2])))
    return entries, problems


def code_problems(entries: list[StatsLine]) -> list[str]:
    """Each long name repeated, each code shared, and each code that can't be a file name."""
    problems: list[str] = []
    by_code: defaultdict[str, list[str]] = defaultdict(list)
    for entry in entries:
        by_code[code_of(entry.long_name)].append(entry.long_name)
    for code, names in sorted(by_code.items()):
        if len(names) > 1:
            problems.append(f"{len(names)} organisms have the code {code!r}: {', '.join(names)}")
        if not CODE.fullmatch(code):
            problems.append(f"{names[0]}'s code {code!r} isn't 1 to 5 upper-case letters or digits")
        elif code.upper() in WINDOWS_DEVICES:
            problems.append(f"{names[0]}'s code {code!r} is a Windows device name")
    return problems


class TarballFolder:
    """The tarball's one folder, named by its first member that is the folder or a file in it,
    as the members are read in order."""

    def __init__(self) -> None:
        self.name: str | None = None

    def long_name_of(self, member: tarfile.TarInfo) -> str | None:
        """The long name a member is the classification file of, or None for the folder.

        Raises RefmapDataError for anything else: a link, another folder, a file elsewhere, or a
        folder whose name can't be one.
        """
        path = PurePosixPath(member.name)
        names_folder = (member.isdir() and len(path.parts) == 1) or (
            member.isfile() and len(path.parts) == 2
        )
        if self.name is None and names_folder and TARBALL_FOLDER.fullmatch(path.parts[0]):
            self.name = path.parts[0]
        if member.isdir() and member.name == self.name:
            return None
        if member.isfile() and len(path.parts) == 2 and path.parts[0] == self.name:
            return path.parts[1]
        raise RefmapDataError(f"unexpected member in the tarball: {member.name!r}")


@dataclass(frozen=True)
class Member:
    sha256: str
    lines: int
    nohit: int


def count_lines(content: bytes) -> int:
    """Lines as Perl's `<FH>` reads them: one per line feed, and a last line without one."""
    return content.count(b"\n") + (1 if content and not content.endswith(b"\n") else 0)


def read_members(tarball: Path) -> tuple[Pin, dict[str, Member], list[str]]:
    """The tarball's size and sha256 (with no URL), each classification file by long name, and a
    problem for each member that isn't one. Reads the tarball once, as a stream."""
    members: dict[str, Member] = {}
    problems: list[str] = []
    folder = TarballFolder()
    with tarball.open("rb") as raw:
        reader = HashingReader(raw)
        try:
            with tarfile.open(fileobj=cast(IO[bytes], reader), mode="r|gz") as tar:
                for member in tar:
                    try:
                        long_name = folder.long_name_of(member)
                    except RefmapDataError as error:
                        problems.append(str(error))
                        continue
                    if long_name is None:
                        continue
                    stream = tar.extractfile(member)
                    if stream is None:
                        raise RefmapDataError(f"can't read {member.name!r} in {tarball}")
                    content = stream.read()
                    if long_name in members:
                        problems.append(f"the tarball holds {member.name!r} twice")
                    members[long_name] = Member(
                        hashlib.sha256(content).hexdigest(),
                        count_lines(content),
                        len(NOHIT_LINE.findall(content)),
                    )
            reader.drain()
        except (tarfile.TarError, EOFError, OSError) as error:
            raise RefmapDataError(f"can't read {tarball}: {error}") from error
    return Pin("", reader.digest.hexdigest(), reader.size), members, problems


def build(
    tarball: Path,
    stats: Path,
    *,
    tarball_url: str,
    stats_url: str,
    panther: str = DEFAULT_RELEASE,
    manifest: Path | None = None,
    organisms: Path | None = None,
) -> dict[str, object]:
    """Write the manifest and the organism list for PANTHER release `panther`, by default its
    files in `pins/`, and return the manifest. Every other release's files are left alone.

    The data's own release name is the folder its tarball is in, such as `2024-06-20` for
    `.../archive/2024-06-20/panther_classifications.tar.gz`. `panther` may be a release that
    isn't pinned yet, but must be shaped like one, such as `20`. Nothing is written if a check
    fails.
    """
    prefix = folder(panther)
    manifest = manifest_path(panther) if manifest is None else manifest
    organisms = organisms_path(panther) if organisms is None else organisms
    entries, problems = read_stats(stats)
    problems += code_problems(entries)
    tarball_pin, members, member_problems = read_members(tarball)
    problems += member_problems
    listed = {entry.long_name: entry for entry in entries}
    for entry in entries:
        found = members.get(entry.long_name)
        if found is None:
            problems.append(f"{entry.long_name} is in {stats.name}, but has no file")
        elif (found.lines, found.lines - found.nohit) != (
            entry.genes,
            entry.genes_with_panther_id,
        ):
            problems.append(
                f"{entry.long_name} has {found.lines:,} lines, {found.lines - found.nohit:,} of "
                f"them with a PANTHER ID, but {stats.name} says {entry.genes:,} and "
                f"{entry.genes_with_panther_id:,}"
            )
    for long_name in sorted(members.keys() - listed.keys()):
        problems.append(f"{long_name} has a file, but no line in {stats.name}")
    if problems:
        raise RefmapDataError(f"can't pin the release: {joined(problems)}")

    stats_sha256 = sha256_file(stats)
    files = {
        f"{prefix}/{CLASSIFICATION}/{code_of(name)}": member.sha256
        for name, member in members.items()
    }
    files[f"{prefix}/{STATS}"] = stats_sha256
    result: dict[str, object] = {
        "release": PurePosixPath(urllib.parse.urlsplit(tarball_url).path).parent.name,
        "version": panther,
        "tarball": Pin(tarball_url, tarball_pin.sha256, tarball_pin.size).to_json(),
        "stats": Pin(stats_url, stats_sha256, stats.stat().st_size).to_json(),
        "files": dict(sorted(files.items())),
    }
    listing = [
        {
            "code": code_of(entry.long_name),
            "long_name": entry.long_name,
            "genes": entry.genes,
            "genes_with_panther_id": entry.genes_with_panther_id,
        }
        for entry in sorted(entries, key=lambda entry: entry.long_name)
    ]
    write_together({manifest: as_json(result), organisms: as_json(listing)})
    return result


def as_json(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_together(contents: Mapping[Path, bytes]) -> None:
    """Write each file beside itself first, then move them all into place."""
    written: list[tuple[Path, Path]] = []
    try:
        for path, content in contents.items():
            handle, partial = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
            with os.fdopen(handle, "wb") as out:
                out.write(content)
            written.append((Path(partial), path))
        for partial, path in written:
            os.replace(partial, path)
    finally:
        for partial, _ in written:
            partial.unlink(missing_ok=True)


# fetch and verify


def release_files(manifest: Mapping[str, object], panther: str) -> dict[str, str]:
    """The manifest's files, each by its sha256. Raises RefmapDataError if any is outside the
    release's folder, so a manifest for another release can't write or check its files."""
    files = checksums(manifest)
    prefix = folder(panther) + "/"
    if outside := [name for name in files if not name.startswith(prefix)]:
        raise RefmapDataError(
            f"the manifest lists files outside {prefix} for PANTHER {panther}: {joined(outside)}"
        )
    return files


def verify_folder(
    data_dir: Path | str | None = None,
    manifest: Path | None = None,
    *,
    panther: str = DEFAULT_RELEASE,
) -> Mismatches:
    """Check the data folder (`PANTHER_DATA_DIR` by default) against a release's manifest, the
    one in `pins/` unless another is given. Raises ValueError for a release refmap doesn't
    pin."""
    check_release(panther)
    manifest = manifest_path(panther) if manifest is None else manifest
    return verify(data_root(data_dir), release_files(read_manifest(manifest), panther))


def fetch(
    data_dir: Path | str | None = None,
    *,
    panther: str = DEFAULT_RELEASE,
    manifest: Path | None = None,
    organisms: Path | None = None,
    tarball: Path | None = None,
    stats: Path | None = None,
) -> bool:
    """Put a pinned release in the data folder, under `refmap/<release>/`. Returns False if it
    was already there.

    `manifest` and `organisms` are the release's files in `pins/` unless given. `tarball` and
    `stats` are local copies; without them, each is downloaded from its pinned URL. Only the files
    that are missing or differ are replaced. Raises ValueError for a release refmap doesn't pin,
    before anything is read or written.
    """
    check_release(panther)
    manifest = manifest_path(panther) if manifest is None else manifest
    organisms = organisms_path(panther) if organisms is None else organisms
    pinned = read_manifest(manifest)
    files = release_files(pinned, panther)
    tarball_pin, stats_pin = pin_of(pinned, "tarball"), pin_of(pinned, "stats")
    try:
        codes = {organism.long_name: organism.code for organism in read_organisms(organisms)}
    except ValueError as error:
        raise RefmapDataError(str(error)) from error
    root = data_root(data_dir)
    before = verify(root, files)
    if before.ok:
        return False
    created = not root.exists()
    root.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=root, prefix=".refmap-fetch-") as work:
            downloads = Path(work)
            if tarball is None:
                tarball = download(tarball_pin.url, downloads / "panther_classifications.tar.gz")
            check_pin(tarball, tarball_pin)
            if stats is None:
                stats = download(stats_pin.url, downloads / "stats")
            check_pin(stats, stats_pin)
            unpacked = downloads / "unpacked"
            save_classification_files(tarball, codes, unpacked / folder(panther) / CLASSIFICATION)
            shutil.copyfile(stats, unpacked / folder(panther) / STATS)
            mismatches = verify(unpacked, files)
            if not mismatches.ok:
                raise RefmapDataError(
                    "the release doesn't match the manifest: "
                    + joined([*mismatches.missing, *mismatches.differing])
                )
            for name in [*before.missing, *before.differing]:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(unpacked / name, target)
    except BaseException:
        if created and not any(root.iterdir()):
            root.rmdir()
        raise
    return True


def build_classification_json(
    data_dir: Path | str | None,
    codes: Iterable[str],
    *,
    panther: str = DEFAULT_RELEASE,
    missing_only: bool = False,
) -> int:
    """Write each organism's classification JSON in a release (`classification_json_file`) from
    its classification file in that release, and return how many were written. With
    `missing_only`, an organism whose JSON is already there is skipped.

    Each is streamed into gzip a batch of mappings at a time, so memory doesn't grow with the
    file, written beside its target and then moved into place, so the API never sends a partial
    file. The gzip header has no name or time, so the same file gives the same bytes.

    Raises ValueError, before writing anything, for a release refmap doesn't pin, or if `codes`
    names an organism refmap doesn't map for in that release, naming them; and MissingDataError if
    an organism's classification file is missing.
    """
    check_release(panther)
    codes = list(codes)
    if unknown := [code for code in codes if code not in organism_codes(panther)]:
        raise ValueError(f"PANTHER {panther}: not organisms refmap maps for: {joined(unknown)}")
    root = data_root(data_dir)
    written = 0
    for code in codes:
        target = classification_json_file(code, root, panther=panther)
        if missing_only and target.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, partial = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
        try:
            with (
                os.fdopen(handle, "wb") as raw,
                gzip.GzipFile(
                    filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=JSON_GZIP_LEVEL
                ) as out,
            ):
                out.write(b'{"organism":' + json_bytes(code) + b',"mappings":[')
                for number, batch in enumerate(
                    batched(
                        classification_mappings(code, root, panther=panther),
                        JSON_BATCH,
                        strict=False,
                    )
                ):
                    items = [{"id": item.id, "panther_id": item.panther_id} for item in batch]
                    out.write((b"," if number else b"") + json_bytes(items)[1:-1])
                out.write(b"]}")
            # mkstemp makes the file readable by its owner only; the API may run as another user.
            os.chmod(partial, JSON_MODE)
            os.replace(partial, target)
        finally:
            Path(partial).unlink(missing_ok=True)
        written += 1
    return written


def json_bytes(value: object) -> bytes:
    """Compact JSON, as UTF-8, with non-ASCII characters as they are, as the API writes JSON."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def check_pin(path: Path, pin: Pin) -> None:
    size = path.stat().st_size
    if size != pin.size:
        raise RefmapDataError(f"{path} has {size} bytes, not the manifest's {pin.size}")
    actual = sha256_file(path)
    if actual != pin.sha256:
        raise RefmapDataError(f"{path}'s sha256 is {actual}, not the manifest's {pin.sha256}")


def save_classification_files(tarball: Path, codes: Mapping[str, str], folder: Path) -> None:
    """Write each classification file in `tarball` to `folder/<code>`, reading the tarball as a
    stream. The path comes from the organism list, never from the member's name. Raises
    RefmapDataError for a member that isn't the file of an organism in the list."""
    folder.mkdir(parents=True)
    tarball_folder = TarballFolder()
    try:
        with tarfile.open(tarball, mode="r|gz") as tar:
            for member in tar:
                long_name = tarball_folder.long_name_of(member)
                if long_name is None:
                    continue
                code = codes.get(long_name)
                if code is None:
                    raise RefmapDataError(
                        f"unexpected member in the tarball: {member.name!r}, an organism that "
                        "isn't in the list"
                    )
                stream = tar.extractfile(member)
                if stream is None:
                    raise RefmapDataError(f"can't read {member.name!r} in {tarball}")
                with (folder / code).open("wb") as out:
                    shutil.copyfileobj(stream, out, CHUNK)
    except (tarfile.TarError, EOFError, OSError) as error:
        raise RefmapDataError(f"can't read {tarball}: {error}") from error
