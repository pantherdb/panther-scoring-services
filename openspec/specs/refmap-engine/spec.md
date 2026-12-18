# refmap-engine Specification

## Purpose

Mapping protein IDs to PANTHER families and subfamilies for one Reference Proteome organism, as RefProteomeMapper's `map_panther.pl` did. It covers the organisms the engine publishes, the `map` command, and the parity checks that prove the port matches the Perl.

## Requirements

### Requirement: Mapping IDs for one organism

The engine SHALL map a list of IDs for one organism in one pinned release, the default release unless the request names another, using that organism's classification file in that release. It SHALL return the organism, and one mapping per ID in input order, with a repeated ID mapped each time. Each mapping gives the ID as submitted, and its PANTHER ID (a subfamily such as `PTHR11360:SF130`, or a family such as `PTHR28011`) or none.

#### Scenario: The data's own test

- **WHEN** release 19's README's `test_geneList` is mapped for `ENDPU` in release 19 against the pinned data
- **THEN** the result's organism is `ENDPU`, and its 450 mappings equal the golden output's first two fields, in order, with none where the golden says `NOHIT`

#### Scenario: Repeated ID

- **WHEN** `U1G4Q5`, `U1GLV9` and `U1G4Q5` are mapped for `ENDPU` in release 19
- **THEN** there are three mappings, in that order: `PTHR11360:SF130`, `PTHR28011`, and `PTHR11360:SF130` again

#### Scenario: Each release's file

- **WHEN** the same IDs are mapped for an organism in release 19 and in release 20
- **THEN** each result comes from that release's classification file alone

### Requirement: Exact lookup

The engine SHALL look each ID up exactly as given. The lookup is case-sensitive, trims nothing, and strips no isoform or version suffix (`REFMAP-1`).

#### Scenario: Lower case

- **WHEN** `u1g4q5` is mapped for `ENDPU`
- **THEN** it has no PANTHER ID, although `U1G4Q5` maps to `PTHR11360:SF130`

#### Scenario: Isoform and version

- **WHEN** `U1G4Q5-2` and `U1G4Q5.1` are mapped for `ENDPU`
- **THEN** neither has a PANTHER ID

### Requirement: IDs with no PANTHER ID

An ID that isn't in the organism's classification file, and an ID the file gives as `NOHIT`, SHALL both have no PANTHER ID. The legacy printed `NOHIT` for both.

#### Scenario: Stored as NOHIT

- **WHEN** `U1HQ27`, which `ENDPU`'s file gives as `NOHIT`, is mapped for `ENDPU`
- **THEN** its PANTHER ID is none, not the text `NOHIT`

#### Scenario: Another organism's ID

- **WHEN** `A0A4Y2E0M5`, which maps to `PTHR47331` in `ARAVE`'s file, is mapped for `ENDPU`
- **THEN** it has no PANTHER ID

### Requirement: Reading a classification file

The engine SHALL read a classification file as `map_panther.pl` does:

- each line loses its final `\n`, but not a `\r` (`REFMAP-3`);
- the first tab-separated field is the ID, and the second its PANTHER ID;
- a later line for an ID replaces an earlier one (`REFMAP-2`);
- a line with no second field gives its ID no PANTHER ID.

#### Scenario: Repeated ID in a file

- **WHEN** a file holds `A1` with `PTHR00001`, then `A1` with `PTHR00002`
- **THEN** `A1` maps to `PTHR00002`

#### Scenario: CRLF line endings

- **WHEN** a file has CRLF line endings
- **THEN** each PANTHER ID it gives ends in `\r`, as the Perl printed it

#### Scenario: No second field

- **WHEN** a file's last line for `A1` has no tab, after an earlier line gave `A1` a PANTHER ID
- **THEN** `A1` has no PANTHER ID

#### Scenario: More fields

- **WHEN** a line holds an ID, a PANTHER ID and a third field
- **THEN** the ID maps to the second field alone

### Requirement: Requests the API would reject

Before reading any data, the engine SHALL refuse a request in any of these cases:

- its organism isn't one the engine publishes;
- it has no IDs;
- an ID is empty, longer than 64 characters, or has a character outside printable ASCII, including whitespace.

The error MUST NOT be an input error, because callers check first. The engine MUST NOT limit how many IDs a request has.

#### Scenario: Unknown organism

- **WHEN** IDs are mapped for `HUMAN`
- **THEN** mapping fails with an error that isn't an input error, and no file is read

#### Scenario: ID with a space

- **WHEN** one of the IDs is `P04 217`
- **THEN** mapping fails with an error that isn't an input error

#### Scenario: A whole genome

- **WHEN** every ID in `ARAVE`'s file, 246,021 of them, is mapped for `ARAVE`
- **THEN** the result has 246,021 mappings, one for each line of the file

### Requirement: Missing classification file

When the organism is one the engine publishes, but its classification file is missing or can't be read, the engine SHALL fail with an error that isn't an input error and that names the file. It MUST NOT return mappings. This is divergence 9: the reference mapped every ID to `NOHIT` (`REFMAP-9`).

#### Scenario: File missing

- **WHEN** IDs are mapped for `ENDPU` with a data folder that has no file for it
- **THEN** mapping fails with an error that isn't an input error and names the missing file

### Requirement: Organisms

The engine SHALL publish, for each pinned release, each organism it maps for in that release, without needing the data folder:

- its code;
- its name as the website showed it, before the code in brackets: the long name's parts but the last, joined with spaces;
- its gene counts, as the release's pinned `stats` gives them: its genes, and how many of them have a PANTHER ID.

It SHALL list them in the order of their long names, as the website did.

#### Scenario: Codes

- **WHEN** release 19's published organisms are read
- **THEN** there are 1,533, including `ENDPU`, `ECO57` and `PEA`, and not `HUMAN`, `MOUSE`, `YEAST` or `ECOLI`

#### Scenario: Names

- **WHEN** the names of `ECO57`, `PEA` and `CAMJE` in release 19 are read
- **THEN** they are "Escherichia coli O157:H7", "Pisum sativum" and "Campylobacter jejuni subsp jejuni serotype O:2"

#### Scenario: Gene counts

- **WHEN** the gene counts of `ENDPU` and `ARAVE` in release 19 are read
- **THEN** `ENDPU` has 9,228 genes, 7,665 of them with a PANTHER ID, and `ARAVE` 246,021 and 126,890

#### Scenario: Order

- **WHEN** release 19's published organisms are listed
- **THEN** the first is `ABRPR` (`Abrus_precatorius_ABRPR`), and the last is `ZYMTI` (`Zymoseptoria_tritici_ZYMTI`)

#### Scenario: Release 20's organisms

- **WHEN** release 20's published organisms are read
- **THEN** they are the organisms of release 20's `stats`, which may differ from release 19's

#### Scenario: Without data

- **WHEN** `PANTHER_DATA_DIR` isn't set
- **THEN** every release's organisms can still be read

### Requirement: Data check

The engine SHALL offer a check that the data folder holds one release's refmap data, the default release's unless another is named: `stats`, and a classification file for every organism that release publishes. The check MUST fail with an error that names the release and what is missing, and MUST NOT read the files' contents.

#### Scenario: Data in place

- **WHEN** the check runs for release 19 on a data folder with release 19's pinned data fetched
- **THEN** it passes

#### Scenario: One file missing

- **WHEN** release 19's `ENDPU` file is removed from the data folder and the check runs for release 19
- **THEN** it fails and names `ENDPU`'s file

#### Scenario: Another release missing

- **WHEN** the check runs for release 20 on a data folder that holds only release 19's data
- **THEN** it fails and names release 20

### Requirement: Mapping from the command line

`panther-engine refmap map` SHALL map IDs for one organism, taken from its arguments or from a file, in the release `--panther` names, or the default release without it. In a file, each line's first tab-separated field is the ID, as the Perl read it. It SHALL print one line per ID, in order: the ID and its PANTHER ID, or `NOHIT`, separated by a tab. With `--json`, it SHALL print the result instead.

#### Scenario: Golden list

- **WHEN** a user maps the file `test_geneList` for `ENDPU` with `--panther 19`
- **THEN** the lines printed equal release 19's golden output's first two fields, and it exits with status 0

#### Scenario: Organism not published

- **WHEN** a user maps IDs for `HUMAN`
- **THEN** it exits with a non-zero status, names the organism, and prints no mappings

### Requirement: Parity with the reference

The engine's tests SHALL check mapping against golden files made by the reference image, for each pinned release, on that release's data:

- the data's test lists against `ENDPU`, or the organism of that release's test list;
- the hand-made lists;
- the made-up classification files.

Each mapping MUST equal the first two fields of its golden line, with none as `NOHIT`. A difference MUST fail the tests, unless `docs/parity/divergences.md` has an approved row for it.

#### Scenario: The goldens

- **WHEN** the tests run with the refmap data of both releases
- **THEN** every golden case of each release gives exactly its golden output against that release

#### Scenario: A difference

- **WHEN** one golden line is changed by hand
- **THEN** the tests fail and name that case and its release

### Requirement: Reference image

A test-only image SHALL run `map_panther.pl` at the parity reference: `4fc6a09` of `pantherdb/RefProteomeMapper`, downloaded when the image is built. The script MUST match its pinned sha256, or the image fails to build. The runtime image MUST NOT contain the script, or Debian's `perl` package.

#### Scenario: Changed script

- **WHEN** the image is built with a pinned sha256 that doesn't match the downloaded script
- **THEN** the build fails, naming the script

#### Scenario: Runtime image

- **WHEN** the API image is built
- **THEN** it has no `map_panther.pl` and no Debian `perl` package

### Requirement: Parity run

`panther-engine refmap parity full` SHALL run, in the reference image, every ID of every organism of the release `--panther` names in a data folder through both the Perl and the engine, with extra IDs generated from a seed. It SHALL report every line that differs, and exit with a non-zero status if any does.

#### Scenario: The pinned data

- **WHEN** the parity run is given each release's pinned data, that release, and a seed
- **THEN** it reports how many IDs it compared for each organism, reports no differences, and exits with status 0

#### Scenario: Same seed

- **WHEN** the extra IDs are generated twice from the same data and seed
- **THEN** they are identical

### Requirement: An organism's whole classification

The engine SHALL export `classification_mappings(organism, data_dir=None, *, panther=DEFAULT_RELEASE)`, yielding every line of the organism's classification file in that release as an `IdMapping`, in order, a repeated ID once per line. Lines MUST be read by the reader `map_ids` uses. It MUST raise `ValueError` for a release the engine doesn't pin, or an organism refmap doesn't map for in that release, before reading, and `MissingDataError`, naming the file, when the file is missing.

#### Scenario: Every line, in order

- **WHEN** release 19's ENDPU file has the lines `U1G4Q5` and `PTHR10351`, `U1HV42` and `NOHIT`, and `U1G4Q5` and `PTHR10351:SF2`, each pair separated by a tab
- **THEN** `classification_mappings("ENDPU", panther="19")` yields `IdMapping("U1G4Q5", "PTHR10351")`, `IdMapping("U1HV42", None)` and `IdMapping("U1G4Q5", "PTHR10351:SF2")`

#### Scenario: Read as map_ids reads it

- **WHEN** a file has a carriage return before a line's end, a line with no tab, a line ending in a tab and a line with a third field
- **THEN** each mapping's `panther_id` is the value `map_ids` would give that line: the value with its `\r`, `None`, an empty string and the second field

#### Scenario: The published files

- **WHEN** every organism's mappings, with each release's data, are written back with `render`, one a line
- **THEN** each is the organism's published file in that release byte for byte, and their counts are its `genes` and `genes_with_panther_id` in that release

#### Scenario: An organism refmap doesn't map for

- **WHEN** `classification_mappings` is called with `NOPE1`, `endpu`, `..` or `ENDPU/x`, or with `panther="18"`
- **THEN** it raises `ValueError` and reads nothing

### Requirement: Data releases

The engine SHALL publish the PANTHER releases refmap serves, `RELEASES`, `("19", "20")` in ascending order, and the one a request that names none reads, `DEFAULT_RELEASE`, `"20"`, from `panther_engine.refmap`, without needing the data folder. Each release MUST be read from `refmap/<release>/`. `DATA_VERSION` MUST no longer be published.

#### Scenario: refmap's releases

- **WHEN** a caller reads `RELEASES` and `DEFAULT_RELEASE` from `panther_engine.refmap`, with `PANTHER_DATA_DIR` unset
- **THEN** they are `("19", "20")` and `"20"`

#### Scenario: An unpinned release

- **WHEN** IDs are mapped for `ENDPU` in release `"18"`
- **THEN** mapping fails with an error that isn't an input error, and no file is read

### Requirement: Pinned releases

The engine SHALL publish `PINNED`, the PANTHER releases refmap has pins for, in ascending order, from `panther_engine.refmap`, without needing the data folder. It MUST hold every release in `RELEASES`. Mapping, the data check and every command SHALL take any pinned release, whether or not refmap serves it yet. Only the API limits a request to `RELEASES`.

#### Scenario: refmap's pinned releases

- **WHEN** a caller reads `PINNED` and `RELEASES` from `panther_engine.refmap`, with `PANTHER_DATA_DIR` unset
- **THEN** `PINNED` is `("19", "20")`, and holds every release in `RELEASES`

#### Scenario: A pinned release that isn't served yet

- **WHEN** a release is pinned, but isn't in `RELEASES` yet, and IDs are mapped for `ENDPU` in it
- **THEN** they're mapped from that release's file under `refmap/<release>/`
