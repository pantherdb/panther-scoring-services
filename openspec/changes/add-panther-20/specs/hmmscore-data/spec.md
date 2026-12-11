# Spec Delta

## ADDED Requirements

### Requirement: The release a command acts on

Every `panther-engine hmmscore data` and `hmmscore sample` command SHALL take `--panther <release>`, naming one of the releases the engine pins, whether or not it serves it yet, and act on that release alone, or on the default release, `20`, without it. A release the engine doesn't pin MUST be refused before anything is read or written, naming the pinned releases.

#### Scenario: The default release

- **WHEN** a user runs `panther-engine hmmscore data verify` with no `--panther`
- **THEN** it checks `hmmscore/20/` against release 20's pin, and nothing under `hmmscore/19/`

#### Scenario: An unpinned release

- **WHEN** a user runs `panther-engine hmmscore data fetch --panther 21`
- **THEN** nothing is downloaded or written, and the command exits with a non-zero status naming the releases 19 and 20

### Requirement: A data sample for release 20

Release 20 SHALL have a data sample of its own, built from release 20's pinned library by the same rules as release 19's, published as its own release asset with its own manifest, with a committed `hmmscan` table of the site's example for each architecture, as release 19's sample has.

#### Scenario: The example's best hit in release 20

- **WHEN** `hmmscan` runs the site's example, human APOE, against release 20's sample
- **THEN** its highest-scoring model is the one it is against release 20's full library

#### Scenario: Release 20's tables on each architecture

- **WHEN** the engine's tests run in the engine image on `linux/amd64` and on `linux/arm64`, with release 20's sample in the data folder
- **THEN** `hmmscan`'s table for the site's example against it equals that architecture's committed release 20 table

#### Scenario: Release 19's sample unchanged

- **WHEN** release 20's sample is published
- **THEN** release 19's sample asset and manifest are unchanged

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in hmmscore's `RELEASES` yet, and a user runs `panther-engine hmmscore data fetch --panther` naming it
- **THEN** it fetches that release into `hmmscore/<release>/`, as for a served release

### Requirement: Pinning a new release

`panther-engine hmmscore data manifest` and `hmmscore sample build`, which pin a release, SHALL take a release the engine doesn't pin yet. They MUST refuse a value that can't name a release, such as `..` or `019`, before anything is read or written.

#### Scenario: Pinning a new release

- **WHEN** a user runs `panther-engine hmmscore data manifest --panther 21` with a release's tarball
- **THEN** it writes release 21's manifest, and leaves release 19's and 20's unchanged

## MODIFIED Requirements

### Requirement: The pinned library

The engine SHALL pin each hmmscore library, releases 19 and 20, in a committed manifest of its own, before it serves it. Each gives:

- the tarball, by URL, size and sha256;
- its member prefix and the number of model files;
- the sha256 of the README, each `globals/` file and `books.sha256`.

`books.sha256` MUST list the sha256 of every model file, sorted by path, in `sha256sum`'s format, with paths relative to `hmmscore/<release>/`.

#### Scenario: Pins

- **WHEN** release 19's manifest is read
- **THEN** it pins `https://data.pantherdb.org/ftp/hmm_scoring/19.0/PANTHER19.0_hmmscoring.tgz` at 18,494,793,691 bytes with the sha256 the survey reported, and the prefix `target/famlib/rel/PANTHER19.0_altVersion/hmmscoring/PANTHER19.0/`

#### Scenario: Release 20's pins

- **WHEN** release 20's manifest is read
- **THEN** it pins `https://data.pantherdb.org/ftp/hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz` at 18,106,278,341 bytes with the sha256 `6b05a77df3918347773019aaf88cab957e0d20f91677c12f61fe5fe9081cef7f`, the prefix `scratch2/debert/panther_build/target_seed_fix/famlib/rel/PANTHER20.0_altVersion/hmmscoring/PANTHER20.0/`, and 133,525 model files

#### Scenario: Checked by hand

- **WHEN** a user runs `shasum -a 256 -c books.sha256` in `hmmscore/19/` or `hmmscore/20/` after a fetch of that release
- **THEN** every line reports OK

### Requirement: Data layout

Each release's hmmscore library SHALL be under `hmmscore/<release>/` in the data folder, at the paths it has in the tarball below the member prefix. It MUST keep only:

- the README;
- the `globals/` files;
- the model files;
- `books.sha256`.

#### Scenario: Kept files

- **WHEN** release 19's library is fetched
- **THEN** `hmmscore/19/` holds the README, `books.sha256`, the `globals/` files and every model file, such as `books/PTHR10000/SF55/hmmer.hmm`

#### Scenario: Skipped files

- **WHEN** a release's library is fetched
- **THEN** no `cluster.pir` or `tree.tree` is written

### Requirement: Pinning the library

`panther-engine hmmscore data manifest` SHALL write the manifest of the release it acts on from that release's tarball, reading it once as a stream, and leave every other release's manifest alone. The same tarball MUST give the same bytes. It MUST write nothing, and name the problem, when the tarball has any of these:

- an unexpected member;
- a member outside its prefix;
- a model file that doesn't read.

#### Scenario: Reproducible manifest

- **WHEN** the command is run twice on the same tarball with the same URL and release
- **THEN** the two manifests are byte-identical

#### Scenario: Unexpected member when pinning

- **WHEN** the tarball holds `books/PTHR10000/notes.txt`
- **THEN** the command writes nothing, and exits with a non-zero status naming the member

### Requirement: Fetching the library

`panther-engine hmmscore data fetch` SHALL stream the pinned tarball of the release it acts on, from its URL or a local copy, and keep only the members the data layout lists. It MUST check these before it moves anything under `hmmscore/<release>/`:

- the tarball's size and sha256;
- every kept file.

When the release's folder already matches its pin, it MUST download nothing. It MUST NOT write under another release's folder.

#### Scenario: Fresh fetch of the library

- **WHEN** a user runs the fetch with `--panther 19` and an empty data folder
- **THEN** every file under `hmmscore/19/` matches release 19's pin, nothing is written under `hmmscore/20/`, and the command exits with status 0

#### Scenario: Library already fetched

- **WHEN** the data folder already matches the release's pin
- **THEN** the command downloads nothing, and exits with status 0

#### Scenario: Wrong library checksum

- **WHEN** the tarball's sha256 differs from the release's pin
- **THEN** nothing is written under `hmmscore/<release>/`, and the command exits with a non-zero status naming both checksums

#### Scenario: Unexpected or unsafe member

- **WHEN** the tarball holds a member that isn't in the data layout, such as `books/PTHR10000/notes.txt` or a path with a `..` component
- **THEN** nothing is written under `hmmscore/<release>/`, and the command exits with a non-zero status naming the member

#### Scenario: Local copy of the library

- **WHEN** a user passes a local copy of the tarball
- **THEN** the command checks and uses it as it would the download, without using the network

### Requirement: Verifying the library

`panther-engine hmmscore data verify` SHALL check a data folder against the pin of the release it acts on, every model file included through `books.sha256`. It lists each file that is missing or differs, and MUST exit with a non-zero status if there is any.

#### Scenario: Changed model file

- **WHEN** one byte of `hmmscore/19/books/PTHR10000/hmmer.hmm` has changed, and the check runs with `--panther 19`
- **THEN** the command lists that file, and exits with a non-zero status

#### Scenario: Changed list

- **WHEN** a release's `books.sha256` differs from its pin
- **THEN** the command lists `books.sha256`, and exits with a non-zero status

### Requirement: Data sample contents

Each release's data sample SHALL hold, under `hmmscore/<release>/` and laid out as that release's full library:

- the README;
- each chosen family's model files, byte for byte;
- their `names.tab` lines, in the full file's order;
- four pressed files, made by the pinned HMMER, of the models the full `binHmm` holds for those families, in its order.

#### Scenario: The library's files

- **WHEN** a release's sample is unpacked
- **THEN** each model file's sha256 is its line in that release's pinned `books.sha256`, and the README's sha256 is that release's pin's

#### Scenario: Every variant

- **WHEN** the survey is run on release 19's sample tarball
- **THEN** every check on families or models that is non-zero for release 19's full library is non-zero for the sample

#### Scenario: The example's best hit

- **WHEN** `hmmscan` runs the site's example, human APOE, against a release's sample
- **THEN** its highest-scoring model is the one it is against that release's full library

### Requirement: Fetching the sample

The engine's command line SHALL fetch the sample tarball named in the committed sample manifest of the release it acts on. It checks the tarball's sha256 before unpacking, unpacks it into the data folder, and checks every file against the manifest. When the folder already matches the manifest, it MUST download nothing.

#### Scenario: Fresh fetch of the sample

- **WHEN** a user runs `panther-engine hmmscore sample fetch --panther 19` with an empty data folder
- **THEN** the sample's files are under `hmmscore/19/`, each matches release 19's sample manifest, and the command exits with status 0

#### Scenario: Sample already fetched

- **WHEN** the data folder already matches the manifest
- **THEN** the command downloads nothing, and exits with status 0

#### Scenario: Wrong sample checksum

- **WHEN** the downloaded tarball's sha256 differs from the manifest's
- **THEN** nothing is unpacked, and the command exits with a non-zero status naming both checksums

#### Scenario: Unsafe paths

- **WHEN** the tarball holds a member with an absolute path, a `..` component or a link
- **THEN** nothing is unpacked, and the command exits with a non-zero status naming the member

#### Scenario: Local copy of the sample

- **WHEN** a user passes a local copy of the tarball
- **THEN** the command checks and unpacks it as it would a download, without using the network

### Requirement: The hmmscore sample in CI

CI SHALL fetch the hmmscore data sample of every pinned release, and run the engine's tests with data required, natively and in the engine image on both architectures. No test that needs a sample MUST be skipped. CI SHALL download a sample only when its manifest has changed since its last download.

#### Scenario: In CI

- **WHEN** CI runs the engine's tests
- **THEN** the hmmscore samples of releases 19 and 20 are in the data folder, data is required, and no test that needs them is skipped

#### Scenario: Unchanged manifest

- **WHEN** CI runs again with the same sample manifests
- **THEN** it downloads neither sample
