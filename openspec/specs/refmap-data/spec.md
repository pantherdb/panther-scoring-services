# refmap-data Specification

## Purpose

The PANTHER 19 classification files that refmap maps against. It covers the pinned release, the organism list generated from it, fetching it with each file saved under its organism code, and checking a data folder against it.

## Requirements

### Requirement: The pinned release

The engine SHALL pin each release of the refmap data, 19 and 20, in a committed manifest of its own, before it serves it. Each manifest gives:

- the release's tarball and its `stats` on `data.pantherdb.org`, under `generic_mapping/archive/<date>/`, each by URL, size and sha256;
- the sha256 of each file as laid out in the data folder.

#### Scenario: Pins

- **WHEN** release 19's manifest is read
- **THEN** it pins the 2024-06-20 release: the tarball's sha256 is `74821b948aaae9482a36dea76595fd0233b3bdfc981fbf39890e0d9f515637af`, `stats`'s is `c48ae2f57cd2ea1d31467dd0516e55b764ff5a327ff5187265ba95c87e4b612e`, and it lists 1,534 files: `stats`, and one classification file per organism

#### Scenario: Release 20's pins

- **WHEN** release 20's manifest is read
- **THEN** it pins the 2026-12-15 release at its `generic_mapping/archive/2026-12-15/` URLs: the tarball's sha256 is `f3cca96f3ee831db2e102df6f8fa6389e68c901cddbde9ed9ebf4424d15f7b3e`, `stats`'s is `945bb04356a3f4608eb0f5abd6500ef3922b80080b999ced7265533d60fe7cbe`, and it lists 1,458 files: `stats`, and one classification file per organism

### Requirement: Data layout

Each release's refmap data SHALL be under `refmap/<release>/` in the data folder:

- `stats`, as published;
- each organism's classification file, byte for byte as published, at `panther_classification/<code>`.

No file name MUST contain a character that Windows refuses in a file name.

#### Scenario: A long name with a colon

- **WHEN** release 19's data is fetched
- **THEN** `Escherichia_coli_O157:H7_ECO57`'s classification file is at `refmap/19/panther_classification/ECO57`, byte for byte the tarball's member

#### Scenario: Names Windows accepts

- **WHEN** the files under `refmap/19/` and `refmap/20/` are listed after a fetch of each
- **THEN** no file name contains `:`, or any other character Windows refuses

### Requirement: Fetching the data

`panther-engine refmap data fetch` SHALL, for the release it acts on:

- download the release's pinned tarball and `stats`, and check each one's sha256 before using it;
- save each classification file under its organism's code;
- check every file against the release's manifest.

When the release's folder already matches its manifest, it MUST download nothing. It MUST NOT write outside the release's folder.

#### Scenario: Fresh fetch

- **WHEN** a user runs the fetch with `--panther 19` and an empty data folder
- **THEN** every file under `refmap/19/` matches release 19's manifest, nothing is written under `refmap/20/`, and the command exits with status 0

#### Scenario: Already fetched

- **WHEN** the data folder already matches the release's manifest
- **THEN** the command downloads nothing, and exits with status 0

#### Scenario: Wrong checksum

- **WHEN** the downloaded tarball's sha256 differs from the release's manifest's
- **THEN** nothing is written under `refmap/<release>/`, and the command exits with a non-zero status naming both checksums

#### Scenario: Unexpected member

- **WHEN** the tarball holds a member that isn't a regular file, or whose name isn't the long name of an organism in the release's list
- **THEN** nothing is written under `refmap/<release>/`, and the command exits with a non-zero status naming the member

#### Scenario: Local copies

- **WHEN** a user passes local copies of the tarball and `stats`
- **THEN** the command checks and uses them as it would downloads, without using the network

### Requirement: Verifying the data

`panther-engine refmap data verify` SHALL check a data folder against the manifest of the release it acts on, list each file that is missing or differs, and exit with a non-zero status if there is any.

#### Scenario: Changed file

- **WHEN** one byte of release 19's `ENDPU` classification file has changed, and the check runs with `--panther 19`
- **THEN** the command lists `refmap/19/panther_classification/ENDPU`, and exits with a non-zero status

### Requirement: The organism list

Each release's organisms the engine publishes SHALL be generated from that release's pinned `stats`, and committed, one list per release:

- one organism per line;
- its code is the last `_` part of its long name;
- its gene counts are its `stats` line's, which equal its file's lines and those with a PANTHER ID;
- the list is in long-name order.

A test with the data MUST fail when a release's `stats` in the data folder gives a different list from that release's.

#### Scenario: Matches the data

- **WHEN** each release's organism list is generated from the `stats` in a data folder with that release's pinned data
- **THEN** it equals that release's committed list

### Requirement: Pinning a release

`panther-engine refmap data manifest` SHALL write the manifest and the organism list of the release it acts on from that release's tarball and `stats`, and leave every other release's alone. It reads the tarball as a stream, without unpacking it. It MUST write nothing, and name the problem, when any of these holds:

- an organism in `stats` has no file, or a file has no line in `stats`;
- a file's line counts differ from its `stats` line;
- the codes aren't unique;
- a code isn't 1 to 5 upper-case letters or digits, or is a Windows device name.

#### Scenario: Reproducible

- **WHEN** the command is given release 19's pinned tarball and `stats`, with their URLs, and `--panther 19`
- **THEN** it writes release 19's committed manifest and organism list, byte for byte, and leaves release 20's unchanged

#### Scenario: Counts disagree

- **WHEN** a file has one more line than its `stats` line counts
- **THEN** the command writes nothing, and exits with a non-zero status naming the organism

#### Scenario: Repeated code

- **WHEN** two long names in `stats` end in the same code
- **THEN** the command writes nothing, and exits with a non-zero status naming both

#### Scenario: Device name

- **WHEN** a long name in `stats` ends in `_CON`
- **THEN** the command writes nothing, and exits with a non-zero status naming it

### Requirement: The refmap data in CI

CI SHALL fetch every pinned release of the refmap data, and run the engine's tests with data required, both natively and in the engine image, so that no test that needs the data is skipped. It SHALL download a release only when its manifest has changed since its last download.

#### Scenario: In CI

- **WHEN** CI runs the engine's tests
- **THEN** the refmap data of releases 19 and 20 is in the data folder, data is required, and no test that needs it is skipped

#### Scenario: Unchanged manifest

- **WHEN** CI runs again with the same manifests
- **THEN** it doesn't download either release from `data.pantherdb.org`

### Requirement: Building the classification JSON

`panther-engine refmap data build-json` SHALL write each organism's `classification_mappings` in the release it acts on as gzipped JSON, `{"organism", "mappings"}`, at `refmap/<release>/classification_json/<code>.json.gz`. Memory MUST NOT grow with the file's size. Each file MUST be moved into place complete and readable by every user, and the same source MUST give the same bytes. `--missing-only` MUST skip organisms whose JSON is there. `fetch` MUST NOT run it.

#### Scenario: Every mapping

- **WHEN** `build-json --panther 19` runs on a data folder holding release 19's ENDPU classification file
- **THEN** `refmap/19/classification_json/ENDPU.json.gz` decompresses to ENDPU's code and every mapping of its file, in order

#### Scenario: The same bytes

- **WHEN** `build-json` runs twice on the same file
- **THEN** both runs write the same bytes, with mode 0644, and leave no partial file

#### Scenario: A missing classification file

- **WHEN** `build-json` runs for an organism whose classification file isn't there
- **THEN** it exits with status 1, naming the file, without a traceback, and writes nothing for that organism

#### Scenario: The release

- **WHEN** `build-json --panther 19` builds ENDPU, ABSGL and ARAVE from release 19's files
- **THEN** each file holds the organism's `classification_mappings` in release 19

### Requirement: The release a command acts on

Every `panther-engine refmap data` command SHALL take `--panther <release>`, naming one of the releases the engine pins, whether or not it serves it yet, and act on that release alone, or on the default release, `20`, without it. A release the engine doesn't pin MUST be refused before anything is read or written, naming the pinned releases.

#### Scenario: The default release

- **WHEN** a user runs `panther-engine refmap data verify` with no `--panther`
- **THEN** it checks `refmap/20/` against release 20's manifest, and nothing under `refmap/19/`

#### Scenario: An unpinned release

- **WHEN** a user runs `panther-engine refmap data fetch --panther 18`
- **THEN** nothing is downloaded or written, and the command exits with a non-zero status naming the releases 19 and 20

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in refmap's `RELEASES` yet, and a user runs `panther-engine refmap data fetch --panther` naming it
- **THEN** it fetches that release into `refmap/<release>/`, as for a served release

### Requirement: Pinning a new release

`panther-engine refmap data manifest`, which pins a release, SHALL take a release the engine doesn't pin yet. It MUST refuse a value that can't name a release, such as `..` or `019`, before anything is read or written.

#### Scenario: Pinning a new release

- **WHEN** a user runs `panther-engine refmap data manifest --panther 21` with a release's tarball and `stats`
- **THEN** it writes release 21's manifest and organism list, and leaves release 19's and 20's unchanged
