# Spec Delta

## ADDED Requirements

### Requirement: PANTHER release on the refmap, HMM scoring and TreeGrafter forms

The refmap, HMM scoring and TreeGrafter forms SHALL each offer a labelled, keyboard-usable choice of the PANTHER releases the versions report lists for that service when it lists more than one, newest first, starting on its default release. Each form SHALL send the release it uses as `panther`: the chosen one, or the service's only release when there's no choice. When the report can't be loaded or lists no release for the service, the form MUST show no choice and send no `panther`.

#### Scenario: The releases offered

- **WHEN** the versions report lists HMM scoring's releases 19 and 20, with 20 the default, and the user opens `/hmmscore`
- **THEN** the form offers PANTHER 20, marked as the default, then PANTHER 19, and PANTHER 20 is chosen

#### Scenario: The chosen release is sent

- **WHEN** the user chooses PANTHER 19 on `/treegrafter` and submits a valid sequence
- **THEN** the request's `input.panther` is `"19"`

#### Scenario: The default is sent

- **WHEN** the user leaves the release on its default, PANTHER 20, and submits a valid HMM scoring request
- **THEN** the request's `input.panther` is `"20"`

#### Scenario: One release, no choice

- **WHEN** the versions report lists only release 19 for refmap, and the user opens `/refmap` and submits valid IDs
- **THEN** the form shows no release choice, and the request's `input.panther` is `"19"`

#### Scenario: No release choice without the versions

- **WHEN** the versions request fails and the user opens `/refmap`
- **THEN** the form shows no release choice, still works, and a submitted request has no `panther`

#### Scenario: Edit and resubmit keeps the release

- **WHEN** the user submits an HMM scoring job with PANTHER 19, then follows "Edit and resubmit" on its page
- **THEN** the form shows the same sequence with PANTHER 19 chosen

### Requirement: The refmap organism selector follows the release

The refmap form's organism selector SHALL offer the organisms the API lists for the chosen release. When the user changes the release, an organism the new release lists MUST stay chosen. One it doesn't list MUST be cleared, and the form MUST say that the organism isn't in that release.

#### Scenario: Each release's organisms

- **WHEN** the user chooses PANTHER 19 on `/refmap` and opens the organism selector
- **THEN** it offers the organisms the API lists for release 19, and no other

#### Scenario: An organism in both releases

- **WHEN** the user has chosen "Endocarpon pusillum (ENDPU)" and changes the release, and both releases list ENDPU
- **THEN** ENDPU stays chosen

#### Scenario: An organism the new release doesn't list

- **WHEN** the user has chosen an organism that release 19 lists and release 20 doesn't, and changes the release from 19 to 20
- **THEN** no organism is chosen, and the form says the organism isn't in PANTHER 20

### Requirement: The job page names its PANTHER release

The page of a `refmap`, `hmmscore` or `treegrafter` job SHALL name the PANTHER release its job read, from the job's `versions.data`, beside its result, so a result is never read as another release's.

#### Scenario: A release 19 job

- **WHEN** the user opens the page of a succeeded `hmmscore` job whose `versions.data` is `[{"service": "hmmscore", "panther": "19", "default": false}]`
- **THEN** the page shows PANTHER 19 beside the result

#### Scenario: A job with no data entry

- **WHEN** the user opens the page of a succeeded `refmap` job whose `versions.data` is empty
- **THEN** the page shows the result, and no release

## MODIFIED Requirements

### Requirement: Versions on every page

Every page SHALL show the API version, the engine version, each external tool with its version, and each service's data with the PANTHER releases the API names for it, marking the default, as `GET /api/v1/versions` reports them and in the order reported, so a result can be traced to what produced it. A tool with a `null` version MUST be shown as not available, not left out. If the versions can't be loaded, the page MUST say so instead of showing an empty list, and the rest of the page MUST still work. If the answer leaves out the tools or the data, the page MUST show the rest of the versions, and the rest of the page MUST still work.

#### Scenario: All versions reported

- **WHEN** the user opens `/` and the API reports versions for the API, the engine and every tool
- **THEN** the page shows the API version, the engine version, and `blastp`, `hmmscan`, `hmmsearch` and `epa-ng` each with its version, in that order

#### Scenario: A tool is missing

- **WHEN** the user opens `/` and the API reports `epa-ng` with a `null` version
- **THEN** the page shows `epa-ng` as not available, and still shows the other tools with their versions

#### Scenario: Versions can't be loaded

- **WHEN** the user opens `/` and the versions request fails
- **THEN** the page says the versions are unavailable, shows no version numbers, and still shows the title and the home page content

#### Scenario: The answer has no tools or data

- **WHEN** the user opens `/csnp` and the API answers the versions with 200 and `{"api": "1.2.3", "engine": "4.5.6"}`
- **THEN** the page shows the API and engine versions, and still shows the title and the cSNP form

#### Scenario: On the not-found page

- **WHEN** the user opens a URL that matches no route
- **THEN** the page shows the versions as it does on `/`

#### Scenario: Versions are not build details

- **WHEN** the page shows the versions
- **THEN** the versions text contains no port numbers, environment variable names, shell commands or file paths

#### Scenario: Each service's data

- **WHEN** the user opens `/` and the API reports the data `[{"service": "csnp", "panther": "10", "default": true}]`
- **THEN** the page shows cSNP's data as PANTHER 10, after the tools, and no other PANTHER release for it

#### Scenario: A service with two releases

- **WHEN** the user opens `/` and the API reports the data `[{"service": "hmmscore", "panther": "19", "default": false}, {"service": "hmmscore", "panther": "20", "default": true}]`
- **THEN** the page shows HMM scoring's data as PANTHER 19 and PANTHER 20, with PANTHER 20 marked as the default
