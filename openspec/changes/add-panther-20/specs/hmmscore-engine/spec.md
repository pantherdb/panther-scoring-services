# Spec Delta

## ADDED Requirements

### Requirement: Pinned releases

The engine SHALL publish `PINNED`, the PANTHER releases hmmscore has pins for, in ascending order, from `panther_engine.hmmscore`, without needing the data folder. It MUST hold every release in `RELEASES`. Scoring, the data check and every command SHALL take any pinned release, whether or not hmmscore serves it yet. Only the API limits a request to `RELEASES`.

#### Scenario: hmmscore's pinned releases

- **WHEN** a caller reads `PINNED` and `RELEASES` from `panther_engine.hmmscore`, with `PANTHER_DATA_DIR` unset
- **THEN** `PINNED` is `("19", "20")`, and holds every release in `RELEASES`

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in `RELEASES` yet, and APOE is scored in it
- **THEN** it's scored against that release's library under `hmmscore/<release>/`

## MODIFIED Requirements

### Requirement: Scoring one protein

The engine SHALL score one protein against the HMM library of one pinned release in the data folder, the default release unless the request names another. It takes the sequence as the API sends it: no header or whitespace, upper-cased, and holding only letters, `.`, `_`, `~` and `*`. It SHALL return the best hit, or no hit. A protein's result MUST NOT depend on anything scored before it, in either release. A release the engine doesn't pin MUST be refused before anything runs, with an error that isn't an input error.

#### Scenario: The site's example

- **WHEN** the help page's APOE is scored in release 19 against release 19's data sample
- **THEN** the hit's PANTHER ID is `PTHR18976:SF2` and its score is `439.0`, as the reference gives

#### Scenario: Order of calls

- **WHEN** APOE is scored, then `test.fasta`'s protein, then APOE again
- **THEN** both APOE results are identical

#### Scenario: Releases in turn

- **WHEN** APOE is scored in release 19, then in release 20, then in release 19 again
- **THEN** both release 19 results are identical, and the release 20 result is release 20's golden

#### Scenario: An unpinned release

- **WHEN** APOE is scored in release `"18"`
- **THEN** scoring fails with an error that isn't an input error, and no tool runs

### Requirement: Data check

The engine SHALL offer a check that the data folder holds one release's hmmscore library, the default release's unless another is named: `globals/names.tab`, the four pressed files of `globals/binHmm`, and `books/`, under `hmmscore/<release>/`. The check MUST fail with an error that names the release and what's missing. It MUST NOT read the files' contents. Scoring SHALL run the check for its release first.

#### Scenario: Data in place

- **WHEN** the check runs for release 19 on a data folder with release 19's data sample fetched
- **THEN** it passes

#### Scenario: One file missing

- **WHEN** `hmmscore/19/globals/binHmm.h3p` is removed from the data folder and the check runs for release 19
- **THEN** it fails and names `globals/binHmm.h3p`

#### Scenario: Another release missing

- **WHEN** the check runs for release 20 on a data folder that holds only release 19's library
- **THEN** it fails and names release 20

### Requirement: Data version

The engine SHALL publish the PANTHER releases hmmscore serves, `RELEASES`, in ascending order, and the one a request that names none reads, `DEFAULT_RELEASE`, from `panther_engine.hmmscore`. Each release's library MUST be read from `hmmscore/<release>/` under the data folder. Reading them MUST NOT need the data folder. `DATA_VERSION` MUST no longer be published.

#### Scenario: hmmscore's release

- **WHEN** a caller reads `RELEASES` and `DEFAULT_RELEASE` from `panther_engine.hmmscore`, with `PANTHER_DATA_DIR` unset
- **THEN** they are `("19", "20")` and `"20"`, and scoring in release 19 reads `hmmscore/19/`

### Requirement: Scoring from the command line

`panther-engine hmmscore score` SHALL score one protein, given as a FASTA file or on standard input, in the release `--panther` names, or the default release without it. It normalises the protein as the API does, then prints the hit's fields, or says there's no hit. `--json` prints the result as JSON. `--cpu` and `--timeout` set the thread count and the time limit. An error MUST go to standard error, with a non-zero exit status.

#### Scenario: The example

- **WHEN** `panther-engine hmmscore score --panther 19` is run on `example/apoe.fasta` with release 19's data sample
- **THEN** it prints `PTHR18976:SF2`, its name, E-value and score, and the alignment, and exits with status 0

#### Scenario: JSON

- **WHEN** the same command is run with `--json`
- **THEN** it prints one JSON object with a `hit` holding `panther_id`, `name`, `evalue`, `score` and `alignment`

#### Scenario: A sequence the API would refuse

- **WHEN** the command is run on a FASTA file whose sequence holds a digit
- **THEN** it prints an error to standard error and exits with a non-zero status

### Requirement: Parity with the reference

The engine's tests SHALL check scoring against golden files that the reference image made on each pinned release's data sample, for every case in that release's golden set. Each result MUST equal the one the reference's best-hit lines and `hmmsearch` reports give, with ties resolved as divergence 13 says. A difference MUST fail the tests, unless `docs/parity/divergences.md` has an approved row for it.

#### Scenario: The goldens

- **WHEN** the tests run with both releases' data samples and HMMER 3.4 on amd64
- **THEN** every golden case of each release gives exactly its golden result against that release

#### Scenario: A difference

- **WHEN** one golden's E-value is changed by hand
- **THEN** the tests fail and name that case and its release

#### Scenario: A tie

- **WHEN** a golden case's best-hit lines list several tied PANTHER IDs
- **THEN** the engine's hit is the one divergence 13 picks among them
