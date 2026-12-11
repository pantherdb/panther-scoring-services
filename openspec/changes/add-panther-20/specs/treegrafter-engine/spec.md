# Spec Delta

## ADDED Requirements

### Requirement: Pinned releases

The engine SHALL publish `PINNED`, the PANTHER releases treegrafter has pins for, in ascending order, from `panther_engine.treegrafter`, without needing the data folder. It MUST hold every release in `RELEASES`. Grafting, the data check and every command SHALL take any pinned release, whether or not treegrafter serves it yet. Only the API limits a request to `RELEASES`.

#### Scenario: treegrafter's pinned releases

- **WHEN** a caller reads `PINNED` and `RELEASES` from `panther_engine.treegrafter`, with `PANTHER_DATA_DIR` unset
- **THEN** `PINNED` is `("19", "20")`, and holds every release in `RELEASES`

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in `RELEASES` yet, and APOE is grafted in it
- **THEN** it's grafted onto that release's library under `treegrafter/<release>/`

## MODIFIED Requirements

### Requirement: Grafting one protein

The engine SHALL graft one protein, given as the API sends it: no header or whitespace, and upper-cased, onto the library of one pinned release, the default release unless the request names another. It SHALL return the graft of the protein's best family, or no hit. A protein's result MUST NOT depend on anything grafted before it, in either release. A release the engine doesn't pin MUST be refused before anything runs, with an error that isn't an input error.

#### Scenario: The site's example

- **WHEN** APOE is grafted in release 19 against release 19's fixture
- **THEN** the hit's PANTHER ID is `PTHR18976:SF2` and its graft node is `AN163`, as EBI's command line gives

#### Scenario: Order of calls

- **WHEN** APOE is grafted, then human HBB, then APOE again
- **THEN** both APOE results are identical

#### Scenario: Releases in turn

- **WHEN** APOE is grafted in release 19, then in release 20, then in release 19 again
- **THEN** both release 19 results are identical, and the release 20 result is release 20's golden

#### Scenario: An unpinned release

- **WHEN** APOE is grafted in release `"18"`
- **THEN** grafting fails with an error that isn't an input error, and no tool runs

### Requirement: The annotation release

The subfamily, graft point, GO terms and protein class SHALL come from the active annotation release of the PANTHER release grafted against, as EBI's `prepare` reads it. The result SHALL name the annotation release it used, and a graft MUST read one annotation release throughout, even when another becomes active while it runs.

#### Scenario: The release named

- **WHEN** a protein is grafted in release 19 with the 2026-08-28 annotation release active for release 19
- **THEN** the result names annotation release 2026-08-28

#### Scenario: Each PANTHER release's own

- **WHEN** a protein is grafted in release 20, where release 19's active annotation release is 2026-08-28
- **THEN** the result names release 20's active annotation release, not 2026-08-28

### Requirement: Data check

The engine SHALL offer a check that the data folder holds one release's treegrafter data, the default release's unless another is named: `famhmm/binHmm`, `Tree_MSF/` and an active annotation release with its folder, under `treegrafter/<release>/`. The check MUST fail with an error that names the release and what's missing. It MUST NOT read the files' contents. Grafting SHALL run the check for its release first.

#### Scenario: Data in place

- **WHEN** the check runs for release 19 on a data folder holding release 19's prepared fixture
- **THEN** it passes

#### Scenario: No active release

- **WHEN** the check runs for a release whose library is in place but no annotation release is active
- **THEN** it fails, and names the missing annotation release

#### Scenario: Another release missing

- **WHEN** the check runs for release 20 on a data folder that holds only release 19's data
- **THEN** it fails and names release 20

### Requirement: Data version

The engine SHALL publish the PANTHER releases treegrafter serves, `RELEASES`, in ascending order, and the one a request that names none reads, `DEFAULT_RELEASE`, from `panther_engine.treegrafter`, without needing the data folder. `DATA_VERSION` MUST no longer be published. It SHALL also offer each PANTHER release's active annotation release, its date and its GO release, read from the data folder.

#### Scenario: The library's release

- **WHEN** a caller reads `RELEASES` and `DEFAULT_RELEASE` from `panther_engine.treegrafter`, with `PANTHER_DATA_DIR` unset
- **THEN** they are `("19", "20")` and `"20"`, and grafting in release 19 reads `treegrafter/19/`

#### Scenario: The active release

- **WHEN** a caller asks for release 19's active annotation release of a data folder where 2026-08-28 is release 19's active one
- **THEN** it gets 2026-08-28, with GO release 2026-08-05

### Requirement: Grafting from the command line

`panther-engine treegrafter score` SHALL graft one protein, given as a FASTA file or on standard input, in the release `--panther` names, or the default release without it. It normalises the protein as the API does, then prints the hit's fields, or says there's no hit. `--json` prints the result as JSON, and `--timeout` sets the time limit. An error MUST go to standard error, with a non-zero exit status.

#### Scenario: The example

- **WHEN** `panther-engine treegrafter score --panther 19` is run on `example/apoe.fasta` with release 19's fixture
- **THEN** it prints `PTHR18976:SF2`, the graft node `AN163`, the GO terms, the protein class and the scores, and exits with status 0

#### Scenario: JSON

- **WHEN** the same command is run with `--json`
- **THEN** it prints one JSON object, with the annotation release and a `hit` holding the hit's fields

#### Scenario: A refused sequence

- **WHEN** the command is run on a FASTA file whose sequence holds a `~`
- **THEN** it prints an error to standard error and exits with a non-zero status

### Requirement: Parity with the reference

The engine's tests SHALL check grafting against golden files that EBI's own command line, at the pinned commit and with the engine's tools, made on each pinned release's fixture for every case in that release's golden set. Each result MUST equal its golden row field for field, with EBI's `-` as no value. A difference MUST fail the tests, unless `docs/parity/divergences.md` has an approved row for it.

#### Scenario: The goldens

- **WHEN** the tests run with both releases' fixtures, HMMER 3.4 and EPA-ng 0.3.8 on amd64
- **THEN** every golden case of each release gives exactly its golden result against that release

#### Scenario: A difference

- **WHEN** one golden's graft node is changed by hand
- **THEN** the tests fail and name that case and its release

#### Scenario: A family that can't be placed

- **WHEN** release 19's golden row for the PTHR11034 case has `-` for its node, GO terms and protein class
- **THEN** the engine's hit for that case in release 19 has no graft node, GO terms or protein class

### Requirement: Reference run

`panther-engine treegrafter parity reference` SHALL run EBI's command line at the pinned commit for every case in the golden set against the release `--panther` names in a data folder, as `treegrafter.sh search` does: `hmmsearch` with its flags, then `treegrafter.py run -e 1e-8 --print-go`. It SHALL save each case's output, one case at a time.

#### Scenario: On the fixture

- **WHEN** the reference run is given release 19's prepared fixture
- **THEN** it writes each case's output, and the APOE case's row names `PTHR18976:SF2` and `AN163`

### Requirement: Parity run

`panther-engine treegrafter parity check` SHALL graft every case of the golden set against the release `--panther` names in a data folder, such as its full library, and compare each result with the reference's output made on that release's data. It SHALL report every case that differs and each case's time, and exit with a non-zero status if any case differs.

#### Scenario: The full library

- **WHEN** the parity run is given a release's full library and the reference's output made on it
- **THEN** it reports each case's time and no differences, and exits with status 0

#### Scenario: Missing outputs

- **WHEN** the parity run is given a case with no reference output
- **THEN** it names that case and exits with a non-zero status
