# Engine Tests

How to run the engine's checks, its tests and its CLI. The engine reuses the API's tooling ([api-stack.md](../design/api-stack.md)). The pinned external tools and the image are in [tech-stack.md](../design/tech-stack.md#pinning-tool-versions).

There are two ways to run everything:

- **In the engine image, with Docker.** This is the way that works on every platform, and the only way the tool tests run: the image has BLAST+ 2.17.0, HMMER 3.4 and EPA-ng 0.3.8.
- **Natively, with uv.** Optional. Quicker for lint and unit tests, but the tool tests skip.

## In the Image

Docker only. Run every command from the repository root:

```sh
docker compose run --rm engine                                      # lint, format, types and tests
docker compose run --rm engine uv run pytest tests/test_tools.py    # one file
docker compose run --rm engine uv run pytest -k metacharacters      # one test, by name
docker compose run --rm engine panther-engine tools                 # the CLI: each tool's version and path
```

- **The first run builds the image.** That takes about two minutes. Later runs reuse it.
- **Rebuild after a change to the image.** That means the `Dockerfile`, `engine/tools-env/` or `engine/uv.lock`. Add `--build`: `docker compose run --rm --build engine`. A changed `uv.lock` without a rebuild still works, but each run then reinstalls the packages in the container.
- **Your working copy is mounted** at `/work/engine`, so the checks run against your edits without a rebuild.
- **A command that writes into the mount can't move a file there from `/tmp`.** They're different file systems, so `os.replace` fails with "Invalid cross-device link". Write beside the target, then replace it, as `treegrafter parity reference` does (`adopt-treegrafter`).
- **Your `.data/` folder is mounted read-only** at `/data`, with `PANTHER_DATA_DIR=/data`. Fetch the cSNP data sample and the refmap data into it first ([Test Data](#test-data)), or the tests that need them skip.
- **Nothing is written into `engine/`.** The image keeps its own environment in `/opt/venv`, and no bytecode or caches land in the mount. A local `engine/.venv` keeps working.
- **`uv.lock` is never rewritten.** If it's out of date with `pyproject.toml`, the run stops. Update it natively with `uv lock` in `engine/`.

### Windows

Clone the repository inside WSL2, for example under `~/` in the Ubuntu distribution, not under `C:\` or `/mnt/c/`. Run the commands from a WSL2 shell, with Docker Desktop's WSL2 integration turned on for that distribution. A clone on the Windows file system is mounted slowly, and doesn't keep Linux file permissions. Both `docker compose run --rm engine` and `docker compose run --rm engine panther-engine tools` were checked this way on 2026-10-29.

## Natively

uv `0.13.6` or later, the same as for the API. Run every command from `engine/`:

```sh
uv sync                                # creates .venv from uv.lock, with the dev group
uv run ruff check && uv run ruff format --check && uv run basedpyright && uv run pytest
```

uv downloads Python 3.13 itself if it isn't on the machine. In VS Code, use the basedpyright extension instead of Pylance, as for the API.

| Command | What it does |
| ------- | ------------ |
| `uv run ruff check` | Lint, including the `S` security rules |
| `uv run ruff format` / `ruff format --check` | Format files, or only report |
| `uv run basedpyright` | Type check `src/` and `tests/`, strict |
| `uv run pytest` | All tests. The tool tests skip, unless the tools are installed |
| `uv run pytest -k metacharacters` | One test, by name |
| `uv run panther-engine --version` | The CLI. `panther-engine tools` reports the tools found on your `PATH` |

**Breaking code on purpose to see a test fail?** Run that check with `PYTHONDONTWRITEBYTECODE=1`, or delete the module's `.pyc` after restoring it. Python reuses its cached bytecode while the source's size and its modification time, in whole seconds, are unchanged, so an edit undone within a second at the same size still runs the broken code (`add-csnp-species-names`, task 1.3).

**The engine must import natively on Windows.** The API imports every service, and so `core/`, and the API runs natively on Windows, where POSIX-only modules such as `resource` don't exist. Import such a module inside the function that needs it, as `peak_memory_mib()` in `core/process.py` does. CI runs on Linux, so it can't see the error. `test_the_engine_imports_where_resource_is_missing_as_on_windows`, in `tests/test_process.py`, checks `resource` alone (`adopt-treegrafter`, task 6.3).

## Tests That Need the Tools

A test that runs a real tool is marked with the tools it needs:

```python
@pytest.mark.tools("blastp")
def test_blastp_finds_the_family() -> None: ...
```

- **Where a tool is missing,** the test is skipped, and the reason names the tool: `needs blastp, epa-ng, not found on PATH`. pytest lists skipped tests at the end of its output.
- **With `PANTHER_REQUIRE_TOOLS=1`,** a missing tool fails the test instead. The engine image sets it, so a broken tool can't pass there by skipping.
- **Tools installed natively at other versions** don't skip. For example, Homebrew's HMMER is 3.1b2. If all four tools are on your `PATH`, `test_the_installed_tools_report_the_pinned_versions` fails unless they are the pinned versions. Run the tool tests in the image.

## Running External Tools

Every external tool is started through `run_tool()` in `src/panther_engine/core/process.py`: an absolute program path, a list of arguments and no shell. Ruff's `S603` reports any other `subprocess` call in the engine whose arguments include a variable. It doesn't report a call made only of string literals, such as `subprocess.run(["/bin/echo", "x"])`, so don't take a clean lint as proof that no such call exists.

**BLAST+'s usage reports are off.** BLAST+ 2.17.0 otherwise sends NCBI a usage report on every run, `-version` included, and where that traffic is dropped it waits about 10 seconds first. `run_tool()` sets `BLAST_USAGE_REPORT=false` for every tool, over whatever the caller's environment has, and the `Dockerfile`'s `tools` stage sets it too, so a `blastp` run by hand in any image doesn't report either.

**A search tool dies with its parent.** `hmmscan`, `hmmsearch`, `blastp` and `epa-ng` run with `run_tool()`'s `die_with_parent`. On Linux, the kernel then kills the tool with `SIGKILL` when the process that started it dies, so a job's worker killed by the out-of-memory killer, or by a broken pool, doesn't leave its search running without its time limit. Other tools, such as the version checks, don't use it: it runs Python in the child before the tool starts, which isn't safe in a process with threads, such as the API's. Its tests in `tests/test_process.py` run on Linux only, natively in CI's `engine` job and in the image. Without an init process, as in the image, a killed tool stays a zombie until something reaps it, so the tests count a zombie as gone.

**Whether a tool worked is its exit status.** EPA-ng 0.3.8 writes its `ERR` lines to standard output, and only the exception that ends it to standard error, such as "what(): Bad tree/ref msa combination (see errors above)", with status 134. On a `~` in a match column, it prints "Output file: …/epa_result.jplace" before it aborts, so the file's name in its output doesn't mean it placed. And don't send `hmmsearch --tblout` to `/dev/stdout` with the report: the two mix, so write the table to a file (`adopt-treegrafter`).

In tests, the `make_tool` fixture (`tests/conftest.py`) writes a fake tool: a small shell script in a temporary folder. `tests/test_process.py` and `tests/test_tools.py` show how to use it.

## Scoring From the Command Line

`panther-engine csnp score` scores one protein as the API's `csnp` job does, for checks by hand and smoke tests. It needs `blastp`, so run it in the image, and the cSNP data sample or the full data. From the repository root:

```sh
docker compose run --rm -T engine sh -c \
  'head -n 2 tests/golden/csnp/release/sample.fasta > /tmp/P26439.fasta &&
   panther-engine csnp score /tmp/P26439.fasta --species HUMAN A10E G15D'
```

It prints tab-separated text:

```text
family        PTHR10366
substitution  age   message            pdel
A10E          220   possibly damaging  0.50
G15D          4200  probably damaging  0.95
```

- **The file holds one protein:** FASTA with one header line, or the sequence alone. It's normalised as the API normalises a request: the header and all whitespace removed, upper case. A file with more than one sequence is refused.
- **Substitutions** are a residue letter, a position and a residue letter, such as `A10E`, in any case.
- **`--species`** is a code of the PANTHER9 BLAST database, such as `HUMAN`.
- **`--json`** prints the result as `score()` returns it. **`--data-dir`** overrides `PANTHER_DATA_DIR`.
- **Exit status 1** for input it can't score, with the reason on standard error.

`panther-engine hmmscore score` scores one protein as the API's `hmmscore` job will: `hmmscan` against the HMM library, the legacy best hit, then `hmmsearch` for the alignment. It needs HMMER 3.4, so run it in the image, with the hmmscore data sample ([Test Data](#the-hmmscore-data-sample)) or the full library. From the repository root:

```sh
docker compose run --rm -T engine panther-engine hmmscore score --panther 19 tests/golden/hmmscore/example/apoe.fasta
```

It prints the hit's fields, tab-separated, then the alignment, as `hmmsearch` wrote it:

```text
panther_id  PTHR18976:SF2
name        APOLIPOPROTEIN E
evalue      2.2e-133
score       439.0
alignment
>> sequence
...
```

- **The protein** is a FASTA file with one header line, or the sequence alone, or standard input for `-` or no file. It's normalised as `csnp score`'s is. A character the API refuses, such as a digit or `-`, is refused (divergence 12).
- **No hit** prints `No hit`: no model reported, or the best one's E-value over 1e-3.
- **`--cpu N`** is `hmmscan`'s and `hmmsearch`'s `--cpu`, 0 by default, which uses the least memory. **`--timeout S`** limits the whole search to S seconds, as the API's time limit will. Past it, the engine raises its `TimeLimitError`, and the command prints its message, "The search took longer than this service allows. Try a shorter sequence.", and exits with status 1. The API writes its own message for a job past its limit (wire-hmmscore). With no `--timeout`, the search isn't limited.
- **`--usage`** prints, to standard error, the wall time and the largest peak memory of the tools it ran, from the kernel's accounting of child processes. Run it in a fresh process for each query.
- **`--json`** prints the result as `score()` returns it. **`--data-dir`** overrides `PANTHER_DATA_DIR`.
- **`--panther`** is the PANTHER release whose library it scores against, under `hmmscore/<release>/`: 19 here. Without it, the command uses the default release, `DEFAULT_RELEASE` in `src/panther_engine/hmmscore/data.py`. A release hmmscore doesn't pin is refused, naming the ones it does, before any tool runs. Every hmmscore command takes any pinned release, served or not.
- **Exit status 1** for input it can't score, missing data or a tool that fails, with the reason on standard error.

`panther-engine treegrafter score` grafts one protein as the API's `treegrafter` job will (`add-treegrafter-job`), and as EBI's `treegrafter.sh search` does: `hmmsearch` against the library's `famhmm/binHmm`, EBI's best family and its 1e-8 cutoff, EPA-ng on that family's tree, then EBI's graft node, with the active annotation release. It needs HMMER 3.4 and EPA-ng 0.3.8, so run it in the image, with the treegrafter data ([Test Data](#the-treegrafter-data)). From the repository root:

```sh
docker compose run --rm -T engine panther-engine treegrafter score --panther 19 tests/golden/treegrafter/example/apoe.fasta
```

`--panther` is the PANTHER release to graft in, 19 here, reading that release's library and its own active annotation release under `treegrafter/<release>/`. Without it, the command uses the default release, `DEFAULT_RELEASE` in `src/panther_engine/treegrafter/data.py`. Every treegrafter command takes it.

It prints the hit's fields, tab-separated, with `-` for no value, then the release it read:

```text
panther_id     PTHR18976:SF2
node_id        AN163
graft_point    PTN002498710
go_terms       GO:0005543,GO:0008203,GO:0033344,...,GO:1903561
protein_class  PC00052
score          172.6
evalue         5.7e-47
domain_score   172.4
domain_evalue  6.8e-47
hmm_from       11
hmm_to         359
ali_from       1
ali_to         306
env_from       1
env_to         311
annotations    2026-08-28
```

- **The protein** is a FASTA file with one header line, or the sequence alone, or standard input for `-` or no file. It's normalised as `hmmscore score`'s is. A character the API refuses is refused, and so are `~` and `-` (divergence 15).
- **No hit** prints `No hit`: no family reported, or the best one's full-sequence E-value over 1e-8.
- **A family that can't be placed,** one of the ten whose tree has a leaf its alignment lacks, prints the family alone, with `-` for the node, graft point, GO terms and protein class, as EBI's code does, and logs a warning.
- **`--timeout S`** limits the whole graft to S seconds: `hmmsearch` gets it, then EPA-ng what's left. Past it, the command prints "The graft took longer than this service allows. Try a shorter sequence." and exits with status 1. With no `--timeout`, the graft isn't limited.
- **`--usage`** prints, to standard error, the wall time and the largest peak memory of the tools it ran. APOE took about 50 s on an M1 Pro on 2026-11-24, almost all of it `hmmsearch`, which took about 44 s for any query, even an empty one, with the library in a Docker volume as through the bind mount: it's reading the 15,683 text HMMs, not the file, which `cat` read in 1.5 s. The spike measured 10 s on the same machine; why needs team verification ([the survey](../parity/treegrafter-library-survey.md#timings)).
- **`--json`** prints the result as `score()` returns it. **`--data-dir`** overrides `PANTHER_DATA_DIR`.
- **Exit status 1** for input it can't graft, missing data, or a tool or EBI's code failing, with the reason on standard error.

## Mapping IDs From the Command Line

`panther-engine refmap map` maps IDs for one organism as the API's `refmap` job does, for checks by hand. It needs the refmap data ([Test Data](#the-refmap-data)), and no external tool. From `engine/`:

```sh
uv run panther-engine refmap map --panther 19 --organism ENDPU U1G4Q5 U1GLV9 U1HQ27 --data-dir ../.data
```

It prints one line per ID, in order, the ID and its PANTHER ID or `NOHIT`, separated by a tab:

```text
U1G4Q5  PTHR11360:SF130
U1GLV9  PTHR28011
U1HQ27  NOHIT
```

- **`--panther`** is the PANTHER release, 19 here, whose data is under `refmap/19/`. Without it, the command reads the default release, `DEFAULT_RELEASE` in `src/panther_engine/refmap/organisms.py`. Every refmap command takes any pinned release, served or not, and refuses a release refmap doesn't pin, naming the ones it does, before it reads anything.
- **`--organism`** is the organism's code, such as `ENDPU`: the last part of its long name. Each release has its own list, `src/panther_engine/refmap/pins/<release>-organisms.json`, with each organism's genes and those with a PANTHER ID, from that release's `stats`. It holds no organism in PANTHER's own 143 genomes, such as `HUMAN`.
- **The IDs** come from the arguments, or from a file with `--file FILE`, read as `map_panther.pl` read its list: the text before the first tab of each line, with every carriage return removed. `--file ../.data/refmap/19/panther_classification/ARAVE` maps the largest genome, 246,021 IDs, in about half a second.
- **The lookup is exact,** as the legacy's was: case-sensitive, with no isoform or version stripped (`REFMAP-1`). A repeated ID is mapped each time.
- **`--json`** prints the result as `map_ids()` returns it, with `null` for `NOHIT`. **`--data-dir`** overrides `PANTHER_DATA_DIR`.
- **Exit status 1** for a request the API would reject, such as an organism refmap doesn't map for or an ID with a space, and for missing data, with the reason on standard error.

## The BLAST+ Time Limit

Each search's time limit grows with the sequence: 60 s, plus 21 ms a residue, times `PANTHER_CSNP_BLAST_TIME_SCALE` (`csnp/blast.py`). A search past its limit fails the job with a `500`.

| Sequence | Residues | Slowest of three searches | Limit | Headroom |
| -------- | -------- | ------------------------- | ----- | -------- |
| A typical protein | 400 | 4 to 6 s | 68.4 s | over 10 times |
| Titin (Q8WZ42) | 34,350 | 274.6 s (267.2, 273.9, 274.6) | 781.4 s | 2.85 times |
| The API's longest accepted sequence: titin, then its first 15,650 residues | 50,000 | 436.9 s (424.0, 427.1, 436.9) | 1,110 s | 2.54 times |

- **Measured on 2026-11-02,** in the arm64 engine image on an Apple M1 Pro, one search at a time. `blastp` runs on one thread, as the legacy did, so each job uses one core. The rate was set so each long query gets at least 2.5 times its slowest search; `tests/test_csnp_blast.py` checks the limit against these times.
- **On a slower machine,** time titin there with the command below, then set `PANTHER_CSNP_BLAST_TIME_SCALE` so its search takes at most 40% of its limit. For example, `2` doubles every limit. Unset or empty, the scale is 1; anything but a positive number fails each job before BLAST+ runs, naming the variable.
- **To time a search,** without a limit that might cut it off, from the repository root, with the sequence alone in `titin.seq`:

  ```sh
  docker compose run --rm -T -v "$PWD/titin.seq:/tmp/titin.seq:ro" engine python -c '
  import time
  from pathlib import Path
  from panther_engine.csnp import blast
  sequence = Path("/tmp/titin.seq").read_text().strip()
  start = time.monotonic()
  blast.search(sequence, Path("/data/csnp/9"), timeout=3600)
  print(f"{len(sequence)} residues: {time.monotonic() - start:.1f} s")'
  ```

## Parity Tests

The parity tests check the port against golden files made by the service's reference. For `csnp`, `tests/test_csnp_golden.py` reads `tests/golden/csnp/`, and compares byte for byte:

| Test | Needs | Checks |
| ---- | ----- | ------ |
| Step 2 | Nothing | `parse_blastp.pl`'s output for the spec's inputs and every generated step-2 run |
| Step 3 | `data("csnp")` | The spec's §7.3 and §7.5, from step 2 on; every family's generated cases; the broken families give "Invalid substitution" |
| Step 1 | `tools("blastp")`, `data("csnp")` | BLAST+ 2.17.0's output for the three sample proteins, and each one's best hit against the legacy `HUMAN` fixture |

`tests/test_csnp_scoring.py` adds `score()` end to end, with `blastp`: spec §7.3 as three calls, one per protein.

`panther-engine csnp parity check` runs the same comparisons and reports every case that differs, by family and SNP id, and the kinds of node the walks reached. From `engine/`, with the data sample:

```sh
uv run panther-engine csnp parity check tests/golden/csnp/generated --data-dir ../.data
```

It exits with status 1 if any case differs. Making the goldens needs the legacy Perl, in the `csnp-reference` image: see [golden-setup.md](../parity/golden-setup.md).

For `refmap`, `tests/test_refmap_golden.py` reads `tests/golden/refmap/`, release 19's goldens. A later release's go in a folder of their own beside them, such as `tests/golden/refmap/20/`. Each mapping must equal the first two fields of the Perl's line, with `NOHIT` for none:

| Test | Needs | Checks |
| ---- | ----- | ------ |
| The made-up files | Nothing | Small classification files for what the release never holds: a repeated ID, CRLF endings, a line with no value, more fields |
| The divergences | Nothing | The port refuses what rows 9 and 10 of [divergences.md](../parity/divergences.md) say it refuses, where the Perl answered `NOHIT`, with the error and the part of its message each case names |
| The cases on ENDPU | `data("refmap")` | The data server's two test lists, every ENDPU ID among them, and the hand-made lists |

`panther-engine refmap parity check` runs the same comparisons and lists every line that differs, by case and line. From `engine/`, with the refmap data:

```sh
uv run panther-engine refmap parity check --panther 19 --data-dir ../.data
```

`--panther` picks the release's data and its golden folder; `--golden DIR` overrides the folder. It exits with status 1 if any line differs. Without a data folder, it still checks the made-up files and the refused cases, lists the cases on ENDPU as not checked, and exits with status 1. Making the goldens needs `map_panther.pl`, in the `refmap-reference` image: see [golden-setup.md](../parity/golden-setup.md#refmap).

For `hmmscore`, `tests/test_hmmscore_parity.py` reads each release's goldens: 19's in `tests/golden/hmmscore/parity/`, and 20's in `tests/golden/hmmscore/20/parity/`. Each case's expected hit comes from the reference's files: `best.tsv`'s tied IDs, with divergence 13 picking one, its name, E-value and score from that line, and the alignment from that ID's `hmmsearch` report, by the CGI's rule:

| Test | Needs | Checks |
| ---- | ----- | ------ |
| The goldens' own checks | Nothing | Every case's inputs and reference files are there; `cgi.xml` agrees with `best.tsv` and the reports; a hand-changed E-value fails, naming its case |
| The cases on the sample | `tools("hmmscan", "hmmsearch")`, `data("hmmscore", panther=<release>)` | Every case of each release gives its golden hit, or no hit, on that release's data sample: `sample/` on amd64, and `sample-arm64/` where a case's result differs on arm64 |

`tests/test_hmmscore_scoring.py` tests each rule with fake tools, and `tests/test_hmmscore_scoring_tools.py` runs `score()` end to end with HMMER 3.4.

`panther-engine hmmscore parity check` runs the same comparison and prints each case's time and each case that differs. From the repository root, with the data sample:

```sh
docker compose run --rm -T engine panther-engine hmmscore parity check --panther 19
```

`--panther` picks the release's data and its goldens: release 19's are in `tests/golden/hmmscore/parity/`, and a later release's in a folder of its own, such as `tests/golden/hmmscore/20/parity/`. `--goldens full` checks the staging run's goldens, with the full library as the data folder. It exits with status 1 if any case differs, or has no reference outputs. Making the goldens needs the CGI and `pantherScore.pl` with HMMER 3.1b2, in the `hmmscore-reference` image: see [golden-setup.md](../parity/golden-setup.md#hmmscore).

**Settle HMMER questions on amd64,** production's architecture. A HMMER build for CPUs without SSE, as a Mac's build of 3.1b2 was (`impl_dummy`), split hits at `.`, `_`, `~`, `-` and an inner `*`, where production's builds didn't (#76, 2026-11-13). And 3.4 on arm64 can give a score a different last digit ([the survey](../parity/hmmscore-library-survey.md#hmmscan-on-arm64)). So the hmmscore reference image is amd64 only. Check what HMMER does on amd64, `treegrafter`'s HMMER included: natively, or under Docker's emulation, which gives amd64's numbers but not its times (`port-hmmscore`).

## Input Errors

A service raises `InputError` (`src/panther_engine/core/errors.py`) when it can't process the input **as a whole**, and only the engine can tell. For example, an organism its data doesn't have. The API fails the job with status `422` and shows the message to the user as it is.

- **Single-item problems go in the result,** not in an exception. One substitution that can't be mapped, or one ID with no family, is a row of the result, so the rest of the input still gets its answers.
- **The message is written for the person who submitted the input.** Say what's wrong and what to fix, in a sentence: "Unknown organism."
- **The message never contains file paths, tool output or internal identifiers.** The API can't tell a safe message from an unsafe one, so review and each service's tests are the guard.
- **Raise it only on purpose.** Never convert other exceptions into it. A bug, a broken data file or a failing tool raises anything else, and the API reports it as a generic `500`.
- **Subclasses are fine,** with any constructor, such as `UnknownOrganism(organism)`. The base class rebuilds them across processes, so they keep their type, message and attributes. `tests/test_errors.py` checks this through a real `spawn` worker.

## Test Data

### The cSNP Data Sample

The cSNP tests read a sample of the cSNP data: one family of the PAML_RST library for each variant the [library survey](../parity/csnp-library-survey.md) found, and the family of the scoring form's example, the whole PANTHER9 BLAST database, the species tree, and the PSEP 1.01 release's copyright statement. The full library is 19.2 GB unpacked, too big for a laptop or a CI runner.

- **Where it lives:** a public release asset of this repository, `csnp-sample-3.tar.gz` (157 MB, 624 MB unpacked), pinned by `engine/src/panther_engine/csnp/sample.json`. The manifest holds the tarball's URL and sha256, the sha256 of each source archive, and the sha256 of each file in the tarball.
- **What it holds:** under `csnp/9/`, the families in `PAML_RST/`, the BLAST database's `blast.phr`, `blast.pin` and `blast.psq` in `blast/`, `species_pthr8_time.nhx` and `PSEP-COPYRIGHT.txt`. The database is whole, so `blastp` finds the same hits as against the full data. The release's 326 MB `blast.fasta` stays out: `blastp` doesn't read it.
- **Where it goes:** the data folder, under `csnp/9/`. The data folder is `PANTHER_DATA_DIR`. For development it's `.data/` at the repository root, which git ignores.

Fetch it natively, from `engine/`:

```sh
uv run panther-engine csnp sample fetch --data-dir ../.data
uv run panther-engine csnp sample verify --data-dir ../.data    # optional: check every file again
```

Or through compose, from the repository root, with `.data/` mounted writable at another path:

```sh
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/.data:/fetch" engine \
  panther-engine csnp sample fetch --data-dir /fetch
```

- **`fetch` checks before it unpacks.** It downloads the tarball over HTTPS, checks its sha256 against the manifest, unpacks it into a temporary folder, checks every file, then moves the files into place. If anything fails, the data folder is left as it was.
- **Run it again any time.** When the folder already matches the manifest, it downloads nothing.
- **`--from FILE`** takes a local copy of the tarball instead of downloading it.
- **`--user "$(id -u):$(id -g)"`** makes you the owner of the fetched files. On Linux, files written by the image's user would otherwise belong to that user, and you couldn't delete them.

### The hmmscore Data Sample

The hmmscore tests read a sample of each release's HMM library: whole families, chosen for the site's example, for `test.fasta`'s hits and for each variant the [library survey](../parity/hmmscore-library-survey.md#the-sample) found. It holds their `names.tab` lines, their models pressed by HMMER 3.4, and the library's README. A full library is about 65 GB, too big for a laptop or a CI runner.

- **Where it lives:** a public release asset of this repository for each PANTHER release, pinned by `engine/src/panther_engine/hmmscore/pins/<release>-sample.json`:

  | Release | Asset | Families | Tarball | Unpacked |
  | ------- | ----- | -------- | ------- | -------- |
  | 19 | `hmmscore-sample-1.tar.gz` | 14 | 33 MB | 135 MB |
  | 20 | `hmmscore-sample-2.tar.gz` | 16 ([why](../parity/hmmscore-library-survey.md#release-20s-sample)) | 39 MB | 160 MB |

  The manifest holds the tarball's URL and sha256, the library tarball it was built from, the HMMER that pressed it, the families, and the sha256 of each file.
- **What it holds:** under `hmmscore/<release>/`, laid out as the full library:
  - the README;
  - `globals/names.tab`;
  - the four pressed files, `globals/binHmm.h3f`, `.h3i`, `.h3m` and `.h3p`;
  - each family's model files in `books/`.

  Like the library, it has no flat `binHmm`. Given the path `globals/binHmm`, `hmmscan` reads the pressed files beside it.
- **Where it goes:** the data folder, under `hmmscore/<release>/`, beside the cSNP sample.

Fetch it natively, from `engine/`:

```sh
uv run panther-engine hmmscore sample fetch --panther 19 --data-dir ../.data
uv run panther-engine hmmscore sample fetch --panther 20 --data-dir ../.data
uv run panther-engine hmmscore sample verify --panther 19 --data-dir ../.data    # optional: check every file again
```

Or through compose, from the repository root, with `.data/` mounted writable at another path:

```sh
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/.data:/fetch" engine \
  panther-engine hmmscore sample fetch --panther 19 --data-dir /fetch
```

`fetch` and `verify` work as they do for the cSNP sample, on the release `--panther` names, under `hmmscore/<release>/`, and never write or check another release's files. They check before they unpack, do nothing when the folder already matches, and take `--from FILE` for a local copy of the tarball.

### The refmap Data

The refmap tests read the whole of each PANTHER release refmap pins, 19 and 20, of the classification files refmap maps against: one file for each Reference Proteome organism, and the `stats` that lists them. At about 150 MB a release, each is the size of the cSNP sample, so there's no refmap sample.

- **Where it lives:** `data.pantherdb.org`, each release in a dated folder of `ftp/generic_mapping/archive/`, a tarball and `stats`. `engine/src/panther_engine/refmap/pins/<release>.json` pins both by URL, size and sha256, and lists the sha256 of every file as laid out in the data folder. What release 19 holds is in [refmap-legacy-behaviour.md](../parity/refmap-legacy-behaviour.md#the-pinned-release).

  | Release | Folder | Organisms | Tarball | Unpacked |
  | ------- | ------ | --------- | ------- | -------- |
  | 19 | `archive/2024-06-20/` | 1,533 | 157 MB | 523 MB |
  | 20 | `archive/2026-12-15/` | 1,457 | 149 MB | 497 MB |

- **Where it goes:** the data folder, under `refmap/<release>/`: `stats`, and each organism's classification file at `panther_classification/<code>`, such as `refmap/20/panther_classification/ENDPU`.
- **Each release on its own.** Every `refmap data` command acts on the release `--panther` names, under `refmap/<release>/`, with that release's pins in `src/panther_engine/refmap/pins/`, and never touches another release's files. Without `--panther`, it acts on the default release.

Fetch it natively, from `engine/`:

```sh
uv run panther-engine refmap data fetch --panther 19 --data-dir ../.data
uv run panther-engine refmap data fetch --panther 20 --data-dir ../.data
uv run panther-engine refmap data verify --panther 20 --data-dir ../.data    # optional: check every file again
```

Or through compose, from the repository root, as for the sample:

```sh
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/.data:/fetch" engine \
  panther-engine refmap data fetch --panther 19 --data-dir /fetch
```

- **`fetch` checks before it saves.** It downloads the tarball and `stats` over HTTPS, and checks each one's size and sha256 against the manifest. Then it reads the tarball as a stream, writes each classification file into a temporary folder in the data folder, checks every file, and moves into place only the files that were missing or differed. If anything fails, nothing under `refmap/<release>/` changes, and nothing is ever written outside it. It took about 30 s on 2026-11-06, almost all of it the download.
- **Run it again any time.** When the folder already matches the manifest, it downloads nothing; the check takes about 2 s.
- **`--tarball FILE` and `--stats FILE`** take local copies instead of downloading them, checked against the same pins.
- **`refmap data build-json --panther 19`** writes each organism's whole classification file in the release as gzipped JSON, `refmap/19/classification_json/<code>.json.gz`, for the API's classification endpoint to send as it is: one mapping per line, in the file's order, read as `map_ids` reads it (`classification_mappings`). It took 53 s for the 1,533 organisms on 2026-11-13, 176 MB; the same file gives the same bytes. `--missing-only` builds only the organisms whose JSON isn't there. `--organisms FILE` can only narrow the release's list: a code the engine doesn't map for in that release is refused before anything is written. `fetch` doesn't run it: build it on the server in the API image, or elsewhere, such as the HPC system, and copy the folder to a live server with `rsync -p --delay-updates`, never in place, as [the runbook](../deployment/runbook-server.md#the-apis-data) shows.
- **`verify`** lists each file of the release that is missing (`missing: PATH`) or differs (`differs: PATH`), and exits with status 1 if there is any. Files the manifest doesn't list, another release's included, are ignored.

**The tarball's folder.** Each tarball holds its files in one folder, whose name differs: `panther_classifications/` in 19's, `panther_classification/` in 20's. `manifest` and `fetch` take the folder the tarball's first member names, and refuse any member that isn't that folder or a file directly in it.

**Why the files are named by code.** The tarball names each file by its organism's long name, as `Escherichia_coli_O157:H7_ECO57`. Ten long names contain `:`, which Windows can't use in a file name, so `fetch` saves each file under its code, as `ECO57`. The code comes from the engine's organism list, never from the member's name, so no member of the tarball can write outside the folder. The published names don't change: `stats` and the organism list keep them (#52, the update to question 4).

**Pinning a new release.** Each PANTHER release has two pin files in `src/panther_engine/refmap/pins/`: its manifest, `<release>.json`, and its organism list, `<release>-organisms.json`. Both are generated from the release's tarball and `stats`, never edited by hand. Pin each release from a dated folder under `generic_mapping/archive/`, never the top level, which moves with every release. Download both, then run from `engine/`, with `--panther` naming the release:

```sh
uv run panther-engine refmap data manifest panther_classifications.tar.gz stats --panther <release> \
  --tarball-url https://data.pantherdb.org/ftp/generic_mapping/archive/<date>/panther_classifications.tar.gz \
  --stats-url https://data.pantherdb.org/ftp/generic_mapping/archive/<date>/stats
```

- **`--panther` may name a release refmap doesn't pin yet:** this is how one is pinned, so only its shape is checked, such as `20`. It writes that release's two files, and leaves every other release's alone.
- **Once its files are committed, the release is pinned.** The engine lists it in `PINNED`, reads its organism list when it's imported, and every command, test and parity run takes it. The API doesn't offer it yet.
- **Serve it only with its data on the server:** add the release to `RELEASES` in `src/panther_engine/refmap/organisms.py`, which lists them in ascending order, in the pull request that's deployed with the release's data. `RELEASES` is what the API offers, and each release in it must be pinned. `DEFAULT_RELEASE` names the release a request that names none reads; changing it is a decision of its own (`add-panther-20`, design.md, decision 2).
- **A change to the organism list's format** needs the new file in place before `panther-engine` runs: write it once from `stats` with a short script, then regenerate both files with the command above.
- **It writes both files only if every check passes:** `stats` and the tarball list the same organisms; each file's lines, and its lines with a PANTHER ID, are the counts its `stats` line gives; and every code is unique, 1 to 5 upper-case letters or digits, and not a Windows device name. Otherwise it names each problem and writes nothing.
- **It reads the tarball once, as a stream,** in about 6 s. The data's own release name in the manifest is the folder its tarball is in, such as `2024-06-20`, and its `version` is the PANTHER release.
- **The same inputs give the same bytes.** Run on release 19's pinned tarball and `stats` with `--panther 19`, it writes the committed files unchanged.
- **Commit both files.** CI's cache is keyed on each release's manifest, so the next run fetches the new release.

### The treegrafter Data

`treegrafter` reads, for each PANTHER release it pins, that release's TreeGrafter library and one PAINT annotation release, its active one. Release 19 is described here. There's no sample: the tests use a committed fixture of three families for each release (`engine/tests/fixtures/treegrafter/` for 19, `engine/tests/fixtures/treegrafter/20/` for 20), and the full data is for checks by hand and the full-library parity run.

- **The library:** `PANTHER19.0_data_trees_hmms_only.tar.gz` on `data.pantherdb.org`, 3.07 GB, 8.2 GB unpacked. `engine/src/panther_engine/treegrafter/pins/19.json` pins it by URL, size and sha256, with its member prefix, its 15,683 families and the sha256 of `library.sha256`, the list of every kept file's sha256.
- **Release 20's library:** `PANTHER20.0_data.tar.gz`, 3.04 GB, with 15,790 families, pinned by `pins/20.json`. It has 19's layout and no annotation file ([the survey](../parity/treegrafter-library-survey.md#release-20s-library)), so it's fetched and verified as 19's is, with `--panther 20`. Its annotation release is PAINT's 2026-12-15, `paint/20.0/2026-12-15/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz`, about 21 MB, from GO's 2026-08-05 release: fetch it with `--panther 20 --annotations 2026-12-15`. Preparing it took about 1 minute on an Apple Silicon Mac. Its fixture, of 19's three families, is `engine/tests/fixtures/treegrafter/20/`.
- **The annotation releases:** each `paint/19.0/<date>/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz`, about 24 MB, pinned in release 19's pin file by date, with its size and sha256, the GO release its README states, and the sha256 of its prepared files' list. 2026-01-05, 2026-06-02 and 2026-08-28 are pinned; the 19.0 releases before them have no TreeGrafter file. `paint/current/` holds the latest: 2026-08-28, on 2026-11-24. Each PANTHER release's annotation releases are pinned in its own pin file, under `paint/<release>.0/`.
- **Where they go:** the data folder, under `treegrafter/19/`: `famhmm/binHmm`, each family's `Tree_MSF/<family>.AN.fasta`, `.bifurcate.newick` and `.newick`, and `library.sha256`. Each release goes under `annotations/<date>/`, as EBI's `prepare` writes it, one JSON file per family, with `prepared.sha256`. `annotations/active` holds the date of the release grafting reads. Each PANTHER release has its own `annotations/`, so making one release's annotation release active never changes another's.
- **The disk it takes:** about 4.4 GB for the library, plus 320 MB per prepared release. A fetch also needs room for the release's file and a release being prepared, in a temporary folder in the data folder, and about 1.4 GB of memory to prepare it.

**The fixture instead of the full data.** To run the API's treegrafter jobs without the full library, install the committed fixture into `.data/`, natively, from `engine/`:

```sh
uv run panther-engine treegrafter data install-fixture --panther 19 --data-dir ../.data
```

It lays release 19's fixture out under `treegrafter/19/` as a fetch would, with its release, 2026-08-28, prepared and active. Only its three families graft: APOE grafts to `PTHR18976:SF2` at `AN163`, and any protein outside them gets no hit. Nothing is checked against the pin, so `data verify` doesn't pass on it. It refuses, writing nothing, a folder that holds the fetched library (`library.sha256`), which the fixture would overwrite; on a folder holding the fixture, it installs it again. `--fixture DIR` takes another fixture; the default is the release's, `tests/fixtures/treegrafter` for 19 and `tests/fixtures/treegrafter/<release>` for a later one, relative to `engine/` (`add-treegrafter-job`, decision 10).

Fetch release 19's library and its annotation release 2026-08-28 natively, from `engine/`:

```sh
uv run panther-engine treegrafter data fetch --panther 19 --annotations 2026-08-28 --data-dir ../.data
uv run panther-engine treegrafter data verify --panther 19 --data-dir ../.data    # optional: check every file again
```

**Name 19's annotation release.** Without `--annotations`, `fetch` takes `paint/current/`'s file, which it resolves only among the release's own pins. Once `paint/current/` holds PANTHER 20's file, a fetch of 19 without `--annotations` is refused as moved on, so 19's fetch names 2026-08-28, its latest pinned release.

Or through compose, from the repository root, as for the samples:

```sh
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/.data:/fetch" engine \
  panther-engine treegrafter data fetch --panther 19 --annotations 2026-08-28 --data-dir /fetch
```

It prints what it did:

```text
fetched PANTHER 19's treegrafter library, and checked every file
prepared release 2026-08-28, with an entry for every tree node
release 2026-08-28 is active
```

- **The library is checked before it's saved.** `fetch` streams the tarball over HTTPS, keeps only what grafting reads, and writes each file into a temporary folder in the data folder. It checks the tarball's size and sha256, and every file, before moving any under `treegrafter/<release>/`, and never writes outside it. It skips the pressed `binHmm` files, the `.tree` files, the PAINT README and the empty `tmp/`. From a local copy, it took 67 s on an M1 Pro on 2026-11-24; the download adds a few minutes. When the folder already matches, it downloads nothing, and the check takes about 15 s.
- **`--annotations current`, the default,** downloads `paint/current/`'s file and README, and resolves the file by its sha256 to the pinned annotation release it is, among the PANTHER release's own pins only. A file no release pins is refused, naming its sha256 and the GO release its README states: pin it first (below). Nothing under `annotations/` changes.
- **`--annotations <date>`** fetches that pinned release. A date that isn't pinned is refused, listing the pinned dates.
- **Preparing a release** runs EBI's `prepare` into a temporary folder, checks that every node of every tree has an entry, all 3,564,945 for 2026-08-28, checks the prepared files against the pin, then moves the folder to `annotations/<date>/` and makes it active. It took 53 s for 2026-08-28, with the library's check.
- **Going back to a release** that's still prepared and verified makes it active without a download, such as `--annotations 2026-06-02`, then `--annotations 2026-08-28` again. Each release stays prepared until you delete its folder. `annotations/active` is replaced atomically, so a graft reads either the old release or the new one.
- **`--library FILE` and `--annotation-file FILE`** take local copies instead of downloading them, checked against the same pins. With `current`, a local release file is resolved by its sha256.
- **`verify`** checks `library.sha256` and every library file it lists, then the active release's `prepared.sha256` and every prepared file it lists. It lists each file that is missing (`missing: PATH`) or differs (`differs: PATH`), and exits with status 1 if there is any, or if no release is active.

**Pinning.** Each PANTHER release's pin file, `src/panther_engine/treegrafter/pins/<release>.json`, is generated, never edited by hand. `--panther` names the release, and may name one treegrafter doesn't pin yet: this is how one is pinned, so only its shape is checked. Every other release's file is left alone. The library's part, from its tarball, keeping the annotation releases already pinned:

```sh
uv run panther-engine treegrafter data manifest --panther 19 PANTHER19.0_data_trees_hmms_only.tar.gz \
  --url https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER19.0_data_trees_hmms_only.tar.gz
```

It reads the tarball once, as a stream, in about 20 s, and writes nothing, naming each problem, for a member the layout doesn't have or a family without one of its three tree files. The member prefix defaults to the release's, such as `PANTHER19.0_data/`; `--prefix` overrides it. A new annotation release, such as `paint/current/`'s once it has moved on, from its file, against a data folder holding that PANTHER release's pinned library:

```sh
uv run panther-engine treegrafter data manifest --panther 19 --release <date> \
  PAINT_TreeGrafter_Annotations_TOTAL.txt.gz --data-dir ../.data
```

It downloads the release's README for its GO release, or takes `--readme FILE`, prepares the release in a temporary folder, and refuses it, naming them, if any tree node has no entry. It took about 1 minute for each of the three releases. Its default URL is `paint/<release>.0/<date>/` for the PANTHER release. The same inputs give the same bytes. Commit the pin file: a new annotation release ships as a pull request that pins it. A new PANTHER release is pinned once its pin file is committed, and every command, test and parity run takes it. It's served by adding it to `RELEASES` in `src/panther_engine/treegrafter/data.py`, which lists them in ascending order, in the pull request that's deployed with its data.

### Tests That Need the Data

A test that reads a service's data is marked with the service, and with the release when it isn't the one `tests/conftest.py` names for the service, `DATA_RELEASES`: 9 for csnp, 19 for refmap and hmmscore. They're named there, not taken from each service's `DEFAULT_RELEASE`, so a test reads the same data when the default moves on:

```python
@pytest.mark.data("csnp")
def test_reads_every_sample_family(csnp_data: Path) -> None: ...


@pytest.mark.data("refmap", panther="20")
def test_reads_release_20(data_dir: Path) -> None: ...


@pytest.mark.data("hmmscore")
def test_every_names_tab_line_reads(hmmscore_data: Path) -> None: ...
```

- **The data folder is `PANTHER_DATA_DIR`,** or `.data/` at the repository root where it isn't set: the `data_dir` fixture. The `csnp_data` fixture is its `csnp/9/` folder, `hmmscore_data` its `hmmscore/19/` folder, and `refmap_data` its `refmap/19/` folder. compose mounts `.data/` read-only at `/data` and sets `PANTHER_DATA_DIR=/data`, so the same tests run in the image.
- **A test of every release** takes refmap's as a parameter, `EACH_RELEASE` in `tests/refmap_fixtures.py`, which marks each with its release's data. The goldens and `tests/test_refmap_release_data.py` run this way.
- **Where the data isn't there,** the test is skipped, and the reason names the data, its release and `PANTHER_DATA_DIR`: `needs the refmap data for PANTHER 20, not found in …`.
- **With `PANTHER_REQUIRE_DATA=1`,** missing data fails the test instead. CI sets it. compose doesn't, so without the data `docker compose run --rm engine` still passes, listing the skips.
- **Each test checks only that the files are there.** `test_the_sample_matches_its_manifest`, and refmap's `test_every_file_matches_the_manifest` for each release, hash every file against their manifests. `test_the_organism_list_is_the_one_the_data_folders_stats_gives` regenerates the organism list from the folder's `stats`, and fails if it differs from the committed one.

### Using the Full Library

The full data unpacks into the same layout, so code never needs to know which it has. From the parent folder of this repository:

```sh
mkdir -p ~/panther-data/csnp/9
tar -xzf panther_build/PAML_RST.tar.gz -C ~/panther-data/csnp/9
tar -xzf PANTHER_PSEP1.01/PANTHER9.blast.tar.gz -C ~/panther-data/csnp/9
cp panther-workspace/legacy/cSNP_analysis/species_pthr8_time.nhx ~/panther-data/csnp/9/
(cd panther-scoring-services/engine && uv run panther-engine csnp sample fetch --data-dir ~/panther-data)
(cd panther-scoring-services/engine && uv run panther-engine csnp data verify --data-dir ~/panther-data)
```

The BLAST archive unpacks to `csnp/9/blast/`, with the `blast.fasta` the sample leaves out; it's harmless. The `fetch` line adds the copyright statement and checks the sample's files, which the full data also holds. Then set `PANTHER_DATA_DIR=~/panther-data`. It needs 19.9 GB free. On an Apple M1 Pro, the steps took 43 s.

**The last line checks every file of the full data** against `engine/src/panther_engine/csnp/full.json`: 25,826 files, each by its sha256. It prints how many are missing and how many differ, names the first 20 of each, and exits with status 1 if there is any. Files it doesn't list, such as `blast.fasta`, are ignored. It took 21 s natively, and 68 s in the engine image with the folder bind-mounted on macOS. A deploy runs it before the API takes traffic; scoring itself checks only that the library, the database and the species tree are there (`check_data()`), so a copy that stopped halfway would otherwise answer "No PANTHER family" for the families it lacks.

`full.json` is generated, from the same pinned inputs as the sample, reading each archive as a stream. The data is frozen, so it shouldn't need rebuilding. To check it, rebuild it from `engine/`; this takes about 30 s, and must give the same bytes:

```sh
uv run panther-engine csnp data manifest ../../panther_build/PAML_RST.tar.gz \
  --blast-archive ../../PANTHER_PSEP1.01/PANTHER9.blast.tar.gz \
  --species ../../panther-workspace/legacy/cSNP_analysis/species_pthr8_time.nhx \
  --readme ../../PANTHER_PSEP1.01/README.txt
git diff --exit-code src/panther_engine/csnp/full.json
```

### The hmmscore Full Library

Each release's HMM library is what the server scores against. No test needs one, and [the survey doc](../parity/hmmscore-library-survey.md#the-full-library) has what was measured on release 19's.

- **What's pinned:** `engine/src/panther_engine/hmmscore/pins/<release>.json` pins the release's tarball on `data.pantherdb.org` by URL, size and sha256, and the folder its members are below. It also pins the sha256 of the README, of each `globals/` file, and of `books.sha256`, which lists the sha256 of each model file.

  | Release | Tarball | Size | Model files | Kept |
  | ------- | ------- | ---- | ----------- | ---- |
  | 19 | `hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz` | 18,494,793,691 bytes | 143,693 | 67.1 GB |
  | 20 | `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz` | 18,106,278,341 bytes | 133,525 | 64.4 GB |

- **Where it goes:** the data folder, under `hmmscore/<release>/`:
  - the README and `books.sha256`;
  - `globals/`: `names.tab`, and the four pressed `binHmm` files as the release ships them;
  - `books/`: each family's `hmmer.hmm`, and each subfamily's.

  Each family's `cluster.pir` and `tree.tree` (9.8 GB in all) stay out: nothing in scoring reads them.

Fetch it from `engine/`:

```sh
uv run panther-engine hmmscore data fetch --panther 19 --data-dir ~/panther-data
uv run panther-engine hmmscore data verify --panther 19 --data-dir ~/panther-data    # optional: check every file again
```

- **Each release on its own.** `--panther` names the release, and its pin, `pins/<release>.json`. Every `hmmscore data` command acts on that release alone, under `hmmscore/<release>/`, or on the default release without it.
- **It streams the tarball,** writing only the kept files into a temporary folder in the data folder. It checks the tarball's size and sha256, and every file, before moving them under `hmmscore/<release>/`. If anything fails, that folder is left as it was, and nothing is ever written outside it.
- **It never presses.** The release's pressed files are kept as they are: HMMER 3.4 can't reproduce them, and its own would move a few scores ([the press check](../parity/hmmscore-library-survey.md#the-press-check)). So fetching needs no HMMER.
- **The disk:** the table's "Kept" for each release, such as 67.1 GB for `hmmscore/19/`, and as much again while a new copy replaces an older one. Downloading doesn't keep the tarball.
- **The time:**
  - on CARC's Endeavour cluster, 19 minutes from the URL and 15 from a local copy, with 330 MiB of memory;
  - at the 6 MB/s measured from a developer's network, the download alone takes about 50 minutes;
  - checking the 143,700 files took about 96 minutes there, on a shared file system, with under 2 minutes of CPU. A server's own disk wasn't measured.
- **Run it again any time.** When the folder already matches the pin, it downloads nothing. It checks every file first, which takes as long as `verify`.

**With a download made first.** `curl -C -` resumes a download that was interrupted. The tarball needs 18.5 GB more, until it's deleted:

```sh
curl -fL -C - -o PANTHER19.0_hmmscoring.tgz https://data.pantherdb.org/ftp/hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz
uv run panther-engine hmmscore data fetch --panther 19 --data-dir ~/panther-data --tarball PANTHER19.0_hmmscoring.tgz
```

`--tarball` checks the local copy against the same pin.

**On a server whose container can't reach `data.pantherdb.org`,** such as the hosting server behind its TLS-inspecting proxy, the host downloads the tarball. Then `fetch` runs in the image, with the tarball's folder mounted read-only, as [the runbook](../deployment/runbook-server.md#the-apis-data) does for refmap's data. From a new folder with 18.5 GB free:

```bash
curl -fL -C - -O https://data.pantherdb.org/ftp/hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz
docker run --rm --user "$(id -u):$(id -g)" -v <the data folder>:/fetch -v "$PWD:/release:ro" <the API image> \
  panther-engine hmmscore data fetch --panther 19 --data-dir /fetch --tarball /release/PANTHER19.0_hmmscoring.tgz
```

The tarball can be deleted afterwards.

**Checking it.** `data verify` checks every file against the pin, each model file through `books.sha256`. It prints how many files are missing and how many differ, names the first 20 of each (`missing: PATH`, `differs: PATH`), and exits with status 1 if there is any. To check the model files by hand, in `hmmscore/19/`, run `shasum -a 256 -c books.sha256`, or `sha256sum -c books.sha256` on Linux.

**Why the pin is two files.** A sha256 for each of the 143,700 files would make a release's pin 15 MB, in the package and in the API image. So `pins/<release>.json` pins the README, the `globals/` files and `books.sha256`. `fetch` writes `books.sha256` into the data folder, where it pins each model file. Its own sha256 is in the pin, so it can't change unnoticed, and `data manifest` regenerates it from the tarball.

**Pinning a new release.** Each PANTHER release's pin, `src/panther_engine/hmmscore/pins/<release>.json`, is generated from its tarball, never edited by hand. From `engine/`, with the tarball downloaded, and `--panther` naming the release:

```sh
uv run panther-engine hmmscore data manifest --panther <release> PANTHER<release>.0_hmmscoring.tgz \
  --url https://data.pantherdb.org/ftp/hmm_scoring/<release>.0/PANTHER<release>.0_hmmscoring.tgz \
  --prefix <the folder its members are below>
```

- **`--panther` may name a release hmmscore doesn't pin yet:** this is how one is pinned, so only its shape is checked, such as `20`. It writes that release's pin, and leaves every other release's alone.
- **It reads the tarball once, as a stream,** in about 4 minutes. It writes nothing, and names the problem, if the tarball has an unexpected member, a member outside its prefix, or a model file that doesn't read.
- **Each release has its own prefix,** the folder its members are below. `--prefix` defaults to release 19's, `target/famlib/rel/PANTHER19.0_altVersion/hmmscoring/PANTHER19.0/`, so pass the new tarball's.
- **The same tarball gives the same bytes.** Run on release 19's tarball with `--panther 19`, it writes the committed pin unchanged. Commit the pin.
- **Once the pin is committed, the release is pinned:** the engine lists it in `PINNED`, and every command, test and parity run takes it. The API doesn't offer it yet.
- **Serve it only with its data on the server:** add the release to `RELEASES` in `src/panther_engine/hmmscore/data.py`, which lists them in ascending order, in the pull request that's deployed with the release's data. `DEFAULT_RELEASE` names the release a request that names none reads; changing it is a decision of its own (`add-panther-20`, design.md, decision 2).

### Publishing a New Sample

A new sample is a new release tag and a new manifest. Old releases stay, so old commits can still fetch their sample. Never replace the asset of an existing release: the manifests that pin it would fail to fetch.

1. **Choose the families** from the survey, and record them in [csnp-library-survey.md](../parity/csnp-library-survey.md). To rebuild the current sample, list its families with `jq -r '.families[]' src/panther_engine/csnp/sample.json > families.txt`.
2. **Build** from `engine/`, with the next tag. The two archives and the species tree must match the checksums in the legacy behaviour spec §7.1:

   ```sh
   uv run panther-engine csnp sample build ../../panther_build/PAML_RST.tar.gz \
     --blast-archive ../../PANTHER_PSEP1.01/PANTHER9.blast.tar.gz \
     --species ../../panther-workspace/legacy/cSNP_analysis/species_pthr8_time.nhx \
     --readme ../../PANTHER_PSEP1.01/README.txt \
     --families families.txt --tag csnp-sample-3
   ```

   It writes `csnp-sample-3.tar.gz` and `src/panther_engine/csnp/sample.json`, in about two minutes. A second build gives the same bytes.
3. **Publish** the tarball. It needs write access to the repository:

   ```sh
   gh release create csnp-sample-3 csnp-sample-3.tar.gz --prerelease \
     --title "cSNP data sample 3" --notes "See docs/parity/csnp-library-survey.md"
   ```

   `--prerelease` keeps the sample from becoming the repository's Latest release. `--latest=false` isn't enough: GitHub makes the only release Latest anyway, as it did with `csnp-sample-1`.
4. **Fetch it** into an empty folder with `fetch --data-dir`, to check the upload.
5. **Commit the manifest.** CI's cache is keyed on it, so the next run fetches the new sample.

### Publishing a New hmmscore Sample

As for the cSNP sample, a new sample is a new release tag and a new manifest, and an existing release's asset is never replaced.

1. **Choose the families,** and record them in [hmmscore-library-survey.md](../parity/hmmscore-library-survey.md#the-sample). To rebuild the current sample, list its families with `jq -r '.families[]' engine/src/panther_engine/hmmscore/pins/19-sample.json > families.txt`.
2. **Build in the engine image for amd64,** which has the pinned HMMER. On amd64, production's architecture, pressing the library's records gives back its `.h3f` byte for byte. On an Apple Silicon Mac, build that image first, then run the build under emulation, from the repository root:

   ```sh
   docker buildx build --platform linux/amd64 --target engine --load -t panther-engine:amd64 .
   docker run --rm --platform linux/amd64 --user "$(id -u):$(id -g)" -v "$PWD/engine:/work/engine" \
     -v <the library tarball's folder>:/library:ro -v <a folder outside the repository>:/out panther-engine:amd64 \
     panther-engine hmmscore sample build --panther 19 /library/PANTHER19.0_hmmscoring.tgz \
     --families /out/families.txt --tag hmmscore-sample-2 --out /out/hmmscore-sample-2.tar.gz
   ```

   - **Mount data at a folder such as `/library`, never `/lib`:** a mount at `/lib` hides the image's own libraries, and every program fails with "no such file or directory".
   - **What it writes:** the tarball in that folder, and the release's sample manifest, `engine/src/panther_engine/hmmscore/pins/<release>-sample.json`, through the mount. `--panther` names the release, whose library must be pinned; its sample needn't be. `hmmscore-sample-1` took 6 minutes under emulation, and a second build gave the same bytes.
   - **What it checks:** the library tarball against the release's pin, and that `hmmpress` is HMMER 3.4. It also checks that the sample's `binHmm.h3m` is the library's records, byte for byte. Otherwise it writes nothing.
3. **Fetch it** into `.data/` with `sample fetch --from` the tarball, and regenerate both `sample-hmmscan` tables ([`engine/tests/golden/hmmscore/README.md`](../../engine/tests/golden/hmmscore/README.md#regenerating)).
4. **Publish** the tarball. It needs write access to the repository. From the folder the tarball is in, which is outside the repository, so `gh` needs `--repo`:

   ```sh
   gh release create hmmscore-sample-2 hmmscore-sample-2.tar.gz --repo pantherdb/panther-scoring-services \
     --prerelease --title "hmmscore data sample 2" --notes "See docs/parity/hmmscore-library-survey.md"
   ```

5. **Fetch it** into an empty folder with `fetch --data-dir`, to check the upload.
6. **Commit the manifest and the tables.** CI's cache is keyed on the manifest, so the next run fetches the new sample.

### Tool Version Fixtures

`tests/fixtures/tool-versions/` holds each tool's version output, recorded in the arm64 image. `tests/test_tools.py` checks the version patterns against it. When a tool's pin changes, rebuild the image, then record each file again from the repository root:

```sh
docker compose build engine
docker compose run --rm -T engine blastp -version > engine/tests/fixtures/tool-versions/blastp.txt
docker compose run --rm -T engine hmmscan -h > engine/tests/fixtures/tool-versions/hmmscan.txt
docker compose run --rm -T engine hmmsearch -h > engine/tests/fixtures/tool-versions/hmmsearch.txt
docker compose run --rm -T engine epa-ng --version > engine/tests/fixtures/tool-versions/epa-ng.txt
```

- **`-T` turns off the terminal,** which would otherwise end each line with a carriage return.
- **Don't add `--build` to these commands.** Without a terminal, the build log goes to standard output, and into the file.
