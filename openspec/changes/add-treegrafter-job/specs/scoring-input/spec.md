# Spec Delta

## ADDED Requirements

### Requirement: treegrafter sequence normalised as cSNP's is

A treegrafter input's `sequence` SHALL be normalised before grafting as a cSNP input's is: leading and trailing whitespace removed, then one FASTA header line at the start removed, then all remaining whitespace removed, then letters upper-cased. Grafting MUST receive the normalised sequence.

#### Scenario: A treegrafter FASTA sequence

- **WHEN** a treegrafter input's `sequence` is `">sp|P02649|APOE_HUMAN Apolipoprotein E\nMKVLWAALLV\nTFLAGCQAKV\n"`
- **THEN** it is accepted, and the sequence grafted is `MKVLWAALLVTFLAGCQAKV`

#### Scenario: A treegrafter sequence in lower case with spaces

- **WHEN** a treegrafter input's `sequence` is `"  mkvl waal\r\n"`
- **THEN** it is accepted, and the sequence grafted is `MKVLWAAL`

### Requirement: treegrafter sequence holds only letters, dots, underscores and stops

A treegrafter input SHALL be rejected when its `sequence`, after normalising, holds a character other than a letter, `.`, `_` or `*`, or has no letters, so `~` and `-` are refused, as divergence row 15 records. It MUST also be rejected when the submitted `sequence` contains more than one `>`, or is longer than 1,000,000 characters before normalising. Each error is on `sequence`, doesn't contain the sequence, and comes before any job starts.

#### Scenario: A treegrafter header with no residues

- **WHEN** a treegrafter input's `sequence` is `">only a header"`, `*` or `"._"`
- **THEN** it is rejected, with the error "The sequence has no residues." on `sequence`

#### Scenario: Two sequences for treegrafter

- **WHEN** a treegrafter input's `sequence` is `">one\nMKV\n>two\nMKV"`
- **THEN** it is rejected, with an error on `sequence`

#### Scenario: A tilde or a dash

- **WHEN** a treegrafter input's `sequence` is `MKV~L` or `MKV-L`
- **THEN** it is rejected, with an error on `sequence` that says the sequence may hold the letters A to Z, `.`, `_` and `*`, and doesn't contain the sequence

#### Scenario: Another character grafting doesn't read

- **WHEN** a treegrafter input's `sequence` is `MKV1L`, `MKV+L`, `MKV>LW` or `MKVÄL`
- **THEN** it is rejected, with an error on `sequence` that doesn't contain the sequence

#### Scenario: Characters EBI's code grafts

- **WHEN** a treegrafter input's `sequence` is `MKV*L`, `mkv.l`, `MKV_L`, `MKVL*` or `"mkvbjouxz\n"`
- **THEN** it is accepted, and the sequence grafted is `MKV*L`, `MKV.L`, `MKV_L`, `MKVL*` or `MKVBJOUXZ`

#### Scenario: Too long before normalising, for treegrafter

- **WHEN** a treegrafter input's `sequence` is 1,000,001 characters, `M` followed by 1,000,000 spaces
- **THEN** it is rejected, with an error on `sequence`, and the residue limit isn't what rejects it

### Requirement: treegrafter residue limit

A treegrafter input SHALL be rejected when its normalised `sequence` has more residues than the limit the API is configured with, 10,000 by default and never more, as divergence row 16 records. Residues are counted as hmmscore's are: every character but a final `*`. The API MUST check it before any job starts, and answer with status 422 and an error on `sequence` that names the limit and doesn't contain the sequence.

#### Scenario: At the default treegrafter residue limit

- **WHEN** the API runs with the default settings and a treegrafter request's `sequence` has 10,000 residues after normalising, or 10,000 letters and a final `*`
- **THEN** the request passes validation

#### Scenario: Past the default treegrafter residue limit

- **WHEN** the API runs with the default settings and a treegrafter request's `sequence` has 10,001 residues after normalising, or 9,998 letters followed by `.*_`, where the inner `*` counts
- **THEN** the API responds with status 422, one error whose `loc` is `["body", "treegrafter", "input", "sequence"]` and whose message names 10,000 residues, and no job is created

#### Scenario: A lower treegrafter residue limit the server sets

- **WHEN** the API runs with `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` set to 5,000, and a treegrafter request's `sequence` has 5,001 residues
- **THEN** the API responds with status 422, with an error on `sequence` whose message names 5,000 residues

#### Scenario: A treegrafter residue limit over the most

- **WHEN** the API starts with `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` set to 10,001
- **THEN** it refuses to start, naming the setting
