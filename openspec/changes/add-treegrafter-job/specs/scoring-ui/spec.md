# Spec Delta

## ADDED Requirements

### Requirement: TreeGrafter form

The UI SHALL offer a TreeGrafter form at `/treegrafter`, linked from the home page and from the TreeGrafter tab. It MUST have one box for a protein sequence, as plain residues or FASTA with one header line, and an action that fills it with human APOE, as the HMM scoring form's example does.

#### Scenario: Open the form from the home page (treegrafter)

- **WHEN** the user opens `/` and follows the link to TreeGrafter
- **THEN** the UI shows `/treegrafter`, with an empty sequence box

#### Scenario: Use the example (treegrafter)

- **WHEN** the user chooses to use an example on `/treegrafter`
- **THEN** the sequence box holds the 317 residues of human APOE that start `MKVLWAALLVTFLAGCQAKV`, as the HMM scoring form's example shows them

### Requirement: TreeGrafter form checks the input before sending

Before sending, the TreeGrafter form SHALL check the sequence against `scoring-input`'s treegrafter rules, with the most residues the API's setting allows, 10,000; the API checks the server's own limit. Letters are A to Z, in either case. Every character but a final `*` counts as a residue. A broken rule MUST be shown on the sequence field, without quoting the sequence, and no request MUST be sent. The form MUST NOT reject a sequence the rules accept.

#### Scenario: Empty TreeGrafter form

- **WHEN** the user submits the TreeGrafter form with no sequence, with only a FASTA header, or with no letters, such as `._*`
- **THEN** the sequence field says the sequence has no residues, and no request is sent

#### Scenario: Two sequences in the TreeGrafter form

- **WHEN** the user submits `">one\nMKV\n>two\nMKV"`
- **THEN** the sequence field says to submit one protein, and no request is sent

#### Scenario: Past the most residues in the TreeGrafter form

- **WHEN** the user submits a sequence of 10,001 letters
- **THEN** the sequence field says it's longer than 10,000 residues, and no request is sent

#### Scenario: A tilde or a dash in the TreeGrafter form

- **WHEN** the user submits `MKV~L` or `MKV-L`
- **THEN** the sequence field says which characters a sequence may hold, without quoting it, and no request is sent

#### Scenario: The characters grafting reads, in the TreeGrafter form

- **WHEN** the user submits `"mkvbjouxz*\n"`, `MKV*L`, `MKV.L` or `MKV_L`
- **THEN** no error is shown, and the request is sent with `service` `treegrafter` and the sequence as typed, which the API normalises

### Requirement: TreeGrafter server field errors shown on the sequence

When the API answers a TreeGrafter request with 422, the form SHALL show each error whose `loc` names `sequence` on the sequence field, with the API's message, and any other error with the form. Editing the sequence MUST clear its server error.

#### Scenario: Past the server's treegrafter residue limit

- **WHEN** the user submits a sequence of 5,001 residues and the API answers 422 with an error on `["body", "treegrafter", "input", "sequence"]` that names the server's limit of 5,000 residues
- **THEN** the sequence field shows that message, and the sequence is unchanged

### Requirement: TreeGrafter submit failures

When the API answers a TreeGrafter request with 503 and problem details, the form SHALL say TreeGrafter is busy, and when to try again from `Retry-After`, or in a few minutes without it. When the API can't be reached, it MUST say so; for any other error but a 422 or 503, that the job couldn't be started. No message MUST show a status code or build details. The form MUST keep the sequence, stay at `/treegrafter`, and stay usable.

#### Scenario: The API is busy (treegrafter)

- **WHEN** the user submits a valid sequence and the API answers 503 with problem details and `Retry-After: 30`
- **THEN** the form says TreeGrafter is busy and to try again in about 30 seconds, with no status code, and the sequence is unchanged

#### Scenario: The API answers 500 (treegrafter)

- **WHEN** the user submits a valid sequence and the API answers 500 with problem details
- **THEN** the form says the job couldn't be started, with no status code or build details

#### Scenario: The network fails (treegrafter)

- **WHEN** the user submits a valid sequence and the request fails with a network error
- **THEN** the form says the scoring service can't be reached, and keeps the sequence

### Requirement: Submitting a TreeGrafter request opens its job

When the API accepts a TreeGrafter request with 202, the UI SHALL open `/jobs/{id}` for the new job. While the request is in flight, the submit action MUST be disabled. If the user has left the form's page by the time the request is accepted, the UI MUST stay where the user went. Following the form's own tab counts as leaving: it starts the form afresh.

#### Scenario: The API accepts the request (treegrafter)

- **WHEN** the user submits a valid sequence and the API answers 202 with a `treegrafter` job
- **THEN** the UI shows `/jobs/{id}` for that job, headed as TreeGrafter

#### Scenario: While submitting the sequence (treegrafter)

- **WHEN** the user has submitted a valid sequence and the API hasn't answered yet
- **THEN** the submit action is disabled

#### Scenario: Leaving the TreeGrafter form while the job starts

- **WHEN** the user submits a valid sequence, opens `/hmmscore` before the API answers, and the API then answers 202
- **THEN** the UI stays at `/hmmscore`, and the job's input is still kept for "Edit and resubmit"

### Requirement: TreeGrafter results on the job page

When a `treegrafter` job has succeeded with a placed hit, the job page SHALL show the hit's PANTHER ID, graft node, graft point, protein class, GO terms in the order given, score and E-value, each exactly as the API gives it, and the date of the annotation release the graft read. The job's versions MUST be shown with it, its treegrafter data among them.

#### Scenario: A placed hit

- **WHEN** the user opens the page of a succeeded `treegrafter` job whose hit is `PTHR00000:SF1` at node `AN1`, graft point `PTN000000001`, protein class `PC00000`, GO terms `GO:0000001` and `GO:0000002`, score `172.6` and E-value `5.7e-47`, from annotations of `2026-08-28`
- **THEN** the page shows each of those values, both GO terms in that order, and the job's API, engine and tool versions, and its treegrafter data as PANTHER 19

#### Scenario: A hit with no GO terms

- **WHEN** the user opens the page of a succeeded `treegrafter` job whose placed hit has no GO terms
- **THEN** the page says the graft point has no GO terms

#### Scenario: A family that can't be placed, on the job page

- **WHEN** the user opens the page of a succeeded `treegrafter` job whose hit is `PTHR11034` with a `null` `node_id`
- **THEN** the page shows `PTHR11034`, its score and E-value, and says the sequence matched that family but couldn't be placed in its tree, so there's no graft point, protein class or GO terms; and shows none of them

#### Scenario: No treegrafter hit on the job page

- **WHEN** the user opens the page of a succeeded `treegrafter` job whose `hit` is `null`
- **THEN** the page says no PANTHER family matched the sequence

#### Scenario: A running treegrafter job

- **WHEN** the user opens the page of a running `treegrafter` job
- **THEN** the page shows no hit

### Requirement: TreeGrafter links open in a new tab

Each link from a TreeGrafter result SHALL open in a new tab, without giving the page it opens a reference back to the app's page, and its accessible name MUST say that it opens in a new tab. The PANTHER ID MUST link to pantherdb.org's family page, as an hmmscore hit's does; the protein class to pantherdb.org's category page for it; and each GO term to AmiGO's page for it. Each ID MUST be encoded in the URL.

#### Scenario: The result's links

- **WHEN** the page shows a hit with PANTHER ID `PTHR00000:SF1`, protein class `PC00000` and GO term `GO:0000001`
- **THEN** the PANTHER ID links to pantherdb.org's family page with `clsAccession` `PTHR00000:SF1`, the protein class to pantherdb.org's category page with `categoryAcc` `PC00000`, and the GO term to AmiGO's term page for `GO:0000001`, each in a new tab, and each accessible name says so

### Requirement: A TreeGrafter job past its time limit on the job page

When a `treegrafter` job has failed past its time limit, with an `error` of status 503, the job page SHALL show the error's `detail` and no result, as for any failed job, and MUST NOT say that the scoring service can't be reached, nor show a status code.

#### Scenario: A graft past its time limit on the job page

- **WHEN** the user opens the page of a `treegrafter` job that failed with status 503 and the `detail` "The graft took longer than this service allows. The server may be busy: try again later, or with a shorter sequence."
- **THEN** the page says the job failed, shows that `detail`, shows no hit, and doesn't say the scoring service can't be reached

## MODIFIED Requirements

### Requirement: The home page shows every service

The home page SHALL show the four services, in the tabs' order, each with what it does and the same "coming soon" mark. A service with a form MUST link to it.

#### Scenario: The four services

- **WHEN** the user opens `/`
- **THEN** the page shows cSNP scoring, ID mapping, HMM scoring and TreeGrafter, with links to the cSNP, refmap, HMM scoring and TreeGrafter forms, and none marked coming soon

### Requirement: The next step from a job's page

A job's page SHALL offer the next step, whatever the job's status: for a `csnp` job, a link to an empty cSNP form; for a `refmap` job, a link to an empty refmap form; for an `hmmscore` job, a link to an empty HMM scoring form; for a `treegrafter` job, a link to an empty TreeGrafter form; for the tools check, a link home.

#### Scenario: A cSNP job

- **WHEN** the user opens the page of a `csnp` job and follows "New cSNP search"
- **THEN** the cSNP form is shown, empty

#### Scenario: An hmmscore job's next step

- **WHEN** the user opens the page of an `hmmscore` job and follows its link to a new HMM scoring search
- **THEN** the HMM scoring form is shown, empty

#### Scenario: A treegrafter job's next step

- **WHEN** the user opens the page of a `treegrafter` job and follows its link to a new TreeGrafter search
- **THEN** the TreeGrafter form is shown, empty

#### Scenario: The tools check

- **WHEN** the user opens the page of a tools job
- **THEN** the page links home

### Requirement: Services marked coming soon

Every service the API can't score yet SHALL be marked "coming soon", in its tab and on the home page, and its tab MUST open a page that says what the service will do, that it's coming soon, and links home. Today the API scores all four services, so none is marked.

#### Scenario: The marks

- **WHEN** the user opens any page
- **THEN** no tab says its service is coming soon

#### Scenario: A service without a form

- **WHEN** a service is marked coming soon, and the user follows its tab
- **THEN** a page says the service is coming soon, says what it will do, and links home

#### Scenario: TreeGrafter's form

- **WHEN** the user follows the TreeGrafter tab
- **THEN** the TreeGrafter form is shown, TreeGrafter is marked as current, and the page has no "coming soon" mark and no notice that TreeGrafter isn't available

#### Scenario: HMM scoring's form

- **WHEN** the user follows the HMM scoring tab
- **THEN** the HMM scoring form is shown, HMM scoring is marked as current, and the page has no "coming soon" mark and no notice that HMM scoring isn't available
