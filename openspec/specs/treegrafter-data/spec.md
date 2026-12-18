# treegrafter-data Specification

## Purpose

The data the treegrafter service grafts with: the pinned PANTHER 19 TreeGrafter library and PAINT annotation releases, fetching, preparing and verifying them, choosing the release grafting reads, and the fixture that developers and CI test against.

## Requirements

### Requirement: The pinned library

The engine SHALL pin each treegrafter library, releases 19 and 20, in a committed manifest of its own, before it serves it. Each gives the tarball by URL, size and sha256, its member prefix, its number of families, and the sha256 of `library.sha256`. `library.sha256` MUST list the sha256 of every file the data layout keeps, sorted by path, in `sha256sum`'s format, with paths relative to `treegrafter/<release>/`.

#### Scenario: Pins

- **WHEN** release 19's manifest is read
- **THEN** it pins `https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER19.0_data_trees_hmms_only.tar.gz` at 3,073,460,727 bytes with sha256 `789c31d7f1e051ae3dfdd4c6c41e97a970395cc490cab52da850d1b5abfd5e4f`, the prefix `PANTHER19.0_data/` and 15,683 families

#### Scenario: Release 20's pins

- **WHEN** release 20's manifest is read
- **THEN** it pins `https://data.pantherdb.org/ftp/downloads/TreeGrafter/PANTHER20.0_data.tar.gz` at 3,036,908,051 bytes with sha256 `51e8205fdf1517062457adaef64743a11b0b45e5363b5f6f89abb0daa35e33ba`, the prefix `PANTHER20.0_data/` and 15,790 families

#### Scenario: Checked by hand

- **WHEN** a user runs `shasum -a 256 -c library.sha256` in `treegrafter/19/` or `treegrafter/20/` after a fetch of that release
- **THEN** every line reports OK

### Requirement: Data layout

Each release's treegrafter library SHALL be under `treegrafter/<release>/` in the data folder, at the paths it has in the tarball below the member prefix. It MUST keep only `famhmm/binHmm`, each family's `.AN.fasta`, `.bifurcate.newick` and `.newick` under `Tree_MSF/`, and `library.sha256`. That release's prepared annotation releases SHALL be under `treegrafter/<release>/annotations/<date>/`.

#### Scenario: Kept files

- **WHEN** release 19's library is fetched
- **THEN** `treegrafter/19/` holds `famhmm/binHmm`, `library.sha256` and, for each family, such as PTHR10000, `Tree_MSF/PTHR10000.AN.fasta`, `Tree_MSF/PTHR10000.bifurcate.newick` and `Tree_MSF/PTHR10000.newick`

#### Scenario: Skipped files

- **WHEN** a release's library is fetched
- **THEN** no pressed `binHmm` file, `.tree` file, `PAINT_Annotations_README`, `tmp/` or annotation file that the tarball holds is written

### Requirement: Pinning the library

`panther-engine treegrafter data manifest` SHALL write the library's part of the manifest of the release it acts on from that release's tarball, reading it once as a stream, and leave every other release's manifest alone. The same tarball MUST give the same bytes. It MUST write nothing, and name the problem, when the tarball has an unexpected member, a member outside its prefix, or a family that lacks one of its three tree files.

#### Scenario: Reproducible manifest

- **WHEN** the command is run twice on the same tarball with the same URL and release
- **THEN** the two manifests are byte-identical

#### Scenario: Unexpected member when pinning

- **WHEN** the tarball holds `PANTHER19.0_data/Tree_MSF/notes.txt`
- **THEN** the command writes nothing, and exits with a non-zero status naming the member

### Requirement: Fetching the library

`panther-engine treegrafter data fetch` SHALL stream the pinned tarball of the release it acts on, from its URL or a local copy, and keep only the members the data layout lists. It MUST check the tarball's size and sha256, and every kept file, before it moves anything under `treegrafter/<release>/`. When the release's folder already matches its pin, it MUST download nothing. It MUST NOT write under another release's folder.

#### Scenario: Fresh fetch of the library

- **WHEN** a user runs the fetch with `--panther 19` and an empty data folder
- **THEN** every library file under `treegrafter/19/` matches release 19's pin, nothing is written under `treegrafter/20/`, and the command exits with status 0

#### Scenario: Library already fetched

- **WHEN** the data folder already matches the release's pin
- **THEN** the command downloads no library, and exits with status 0

#### Scenario: Wrong library checksum

- **WHEN** the tarball's sha256 differs from the release's pin
- **THEN** nothing is written under `treegrafter/<release>/`, and the command exits with a non-zero status naming both checksums

#### Scenario: Unsafe member

- **WHEN** the tarball holds a member that isn't in the data layout, or a path with a `..` component
- **THEN** nothing is written under `treegrafter/<release>/`, and the command exits with a non-zero status naming the member

#### Scenario: Local copy of the library

- **WHEN** a user passes a local copy of the tarball
- **THEN** the command checks and uses it as it would the download, without using the network

### Requirement: Pinned annotation releases

Each PANTHER release's manifest SHALL pin each PAINT annotation release the engine can fetch for it, by its date: the URL of its `PAINT_TreeGrafter_Annotations_TOTAL.txt.gz` under `paint/<release>.0/<date>/` on `data.pantherdb.org`, its size and sha256, and the GO release date its README states on its second line. It SHALL also pin the sha256 of the list of the release's prepared files.

#### Scenario: The current release at the time of writing

- **WHEN** release 19's manifest is read
- **THEN** it pins release 2026-08-28 at `https://data.pantherdb.org/ftp/downloads/paint/19.0/2026-08-28/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz`, 23,980,614 bytes, sha256 `03ad195b42a48ff2fb0caadd337bf2c98464382855618c1f14fe2869b3d6bf3f`, with GO release 2026-08-05

#### Scenario: Release 20's annotation release

- **WHEN** release 20's manifest is read
- **THEN** it pins release 2026-12-15 at `https://data.pantherdb.org/ftp/downloads/paint/20.0/2026-12-15/PAINT_TreeGrafter_Annotations_TOTAL.txt.gz`, 20,665,689 bytes, sha256 `de7f90210641ec323d2bdec42c49f943024ed6fe75064cc3687565d9712776b1`, with GO release 2026-08-05

#### Scenario: A README without the GO release

- **WHEN** a PAINT release is pinned whose README's second line isn't `GO release date: YYYY-MM-DD`
- **THEN** nothing is written, and the command exits with a non-zero status saying the README doesn't state its GO release on its second line

### Requirement: Fetching a release by date

`panther-engine treegrafter data fetch --annotations <date>` SHALL fetch that annotation release, pinned for the PANTHER release the command acts on, from its URL or a local copy, check its size and sha256, prepare it, and make it that PANTHER release's active annotation release. It MUST refuse a date that PANTHER release's manifest doesn't pin, and write nothing.

#### Scenario: A pinned date

- **WHEN** a user fetches annotation release 2026-08-28 with `--panther 19` into a data folder that holds release 19's library
- **THEN** `treegrafter/19/annotations/2026-08-28/` holds its prepared files, and it is release 19's active annotation release

#### Scenario: Wrong release checksum

- **WHEN** the downloaded file's sha256 differs from the release's pin
- **THEN** nothing changes under `treegrafter/<release>/annotations/`, and the command exits with a non-zero status naming both checksums

#### Scenario: An unpinned date

- **WHEN** a user asks for a date the PANTHER release's manifest doesn't pin, such as 2026-08-28 with `--panther 20`
- **THEN** nothing is downloaded or written, and the command exits with a non-zero status listing that PANTHER release's pinned dates

### Requirement: Fetching the current release

With `--annotations current`, or no `--annotations`, the fetch SHALL download the file under `paint/current/` and resolve it to the annotation release, pinned for the PANTHER release the command acts on, with the same sha256, which it then fetches as by date. When none of that PANTHER release's pins matches, it MUST write nothing, and name the file's sha256 and the GO release that `paint/current/README` states.

#### Scenario: The current release is pinned

- **WHEN** `paint/current/` holds the file pinned as release 19's annotation release 2026-08-28, and the fetch runs with `--panther 19`
- **THEN** the fetch prepares release 2026-08-28, makes it release 19's active annotation release, and says that `current` is 2026-08-28

#### Scenario: The current release has moved on

- **WHEN** `paint/current/` holds a file whose sha256 none of the PANTHER release's pins has, such as release 20's file when the fetch runs with `--panther 19`
- **THEN** nothing changes under `treegrafter/19/annotations/`, and the command exits with a non-zero status naming the file's sha256 and its GO release

### Requirement: Preparing a release

Preparing an annotation release SHALL run EBI's `prepare` on it, and keep its per-family files and a sha256 list of them under `treegrafter/<release>/annotations/<date>/`. Before the annotation release becomes active, the engine MUST check that every node of every tree in that PANTHER release's library has an entry, and that the list matches the annotation release's pin. On a failure, nothing changes, and the missing nodes or differing files are named.

#### Scenario: Every node covered

- **WHEN** annotation release 2026-08-28 is prepared against release 19's full library
- **THEN** all 3,564,945 tree nodes have an entry, and the annotation release becomes active

#### Scenario: A missing node

- **WHEN** an annotation release without an entry for one tree node of its PANTHER release's library is prepared
- **THEN** it doesn't become active, and the command exits with a non-zero status naming that node

#### Scenario: Release 20's annotations

- **WHEN** release 20's pinned annotation release is prepared against release 20's full library
- **THEN** every tree node has an entry, and it becomes release 20's active annotation release

### Requirement: The active release

Grafting in a PANTHER release SHALL read that release's annotation release that its last successful fetch made active. Each PANTHER release MUST have its own active annotation release, which a fetch for another PANTHER release doesn't change. Making an annotation release active MUST be atomic: a graft reads either the old one or the new one. Fetching an annotation release that's already prepared and verified MUST make it active without downloading it again.

#### Scenario: Switching releases

- **WHEN** annotation release 2026-08-28 is release 19's active one, and a user fetches another pinned annotation release for release 19
- **THEN** the other becomes release 19's active annotation release, and both stay prepared under `treegrafter/19/annotations/`

#### Scenario: Back to a prepared release

- **WHEN** a user fetches release 19's annotation release 2026-08-28 again, and it's still prepared and verified
- **THEN** nothing is downloaded, and 2026-08-28 becomes release 19's active annotation release

#### Scenario: Each PANTHER release's own

- **WHEN** a user fetches an annotation release for release 20
- **THEN** release 19's active annotation release is unchanged

### Requirement: Verifying the data

`panther-engine treegrafter data verify` SHALL check the library of the release it acts on against its pin, every file included through `library.sha256`, and that release's active annotation release's prepared files against their list. It lists each file that is missing or differs, and MUST exit with a non-zero status if there is any.

#### Scenario: Changed alignment

- **WHEN** one byte of `treegrafter/19/Tree_MSF/PTHR10000.AN.fasta` has changed, and the check runs with `--panther 19`
- **THEN** the command lists that file, and exits with a non-zero status

#### Scenario: Changed prepared file

- **WHEN** one prepared file of a release's active annotation release has changed
- **THEN** the command lists that file, and exits with a non-zero status

### Requirement: The fixture

The engine's tests SHALL have a committed fixture for each pinned release, of three whole families cut from that release's pinned library and annotation release: PTHR18976, PTHR11442 and PTHR11034 for release 19, and the same families for release 20 where it has them. Each holds the families' HMMs in `famhmm/binHmm`, their tree files, and their lines of the annotation file, with each file's source and sha256 in its README. Tests prepare it with EBI's `prepare`.

#### Scenario: The same graft as the full library

- **WHEN** APOE is grafted against a release's prepared fixture, and against that release's full library with the same annotation release
- **THEN** the two results are identical

#### Scenario: Prepared in a test

- **WHEN** a test prepares a release's fixture annotation lines into a temporary data folder
- **THEN** that release's data check passes there

### Requirement: Building the fixture

`panther-engine treegrafter data fixture` SHALL cut a release's fixture from that release's fetched library and a fetched annotation release, for the families it's given. The same library, annotation release and families MUST give the same bytes.

#### Scenario: Rebuilt fixture

- **WHEN** release 19's fixture is rebuilt from release 19's pinned library and annotation release 2026-08-28
- **THEN** every file is byte-identical to release 19's committed fixture

### Requirement: The release a command acts on

Every `panther-engine treegrafter data` command SHALL take `--panther <release>`, naming one of the PANTHER releases the engine pins, whether or not it serves it yet, and act on that release's library and annotation releases alone, or on the default release, `20`, without it. A PANTHER release the engine doesn't pin MUST be refused before anything is read or written, naming the pinned releases.

#### Scenario: The default release

- **WHEN** a user runs `panther-engine treegrafter data verify` with no `--panther`
- **THEN** it checks `treegrafter/20/` against release 20's pins, and nothing under `treegrafter/19/`

#### Scenario: An unpinned release

- **WHEN** a user runs `panther-engine treegrafter data fetch --panther 18`
- **THEN** nothing is downloaded or written, and the command exits with a non-zero status naming the releases 19 and 20

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in treegrafter's `RELEASES` yet, and a user runs `panther-engine treegrafter data fetch --panther` naming it
- **THEN** it fetches that release into `treegrafter/<release>/`, as for a served release

### Requirement: Pinning a new release

`panther-engine treegrafter data manifest`, which pins a release's library and its annotation releases, SHALL take a PANTHER release the engine doesn't pin yet. It MUST refuse a value that can't name a release, such as `..` or `019`, before anything is read or written.

#### Scenario: Pinning a new release

- **WHEN** a user runs `panther-engine treegrafter data manifest --panther 21` with a release's library tarball
- **THEN** it writes release 21's manifest, and leaves release 19's and 20's unchanged
