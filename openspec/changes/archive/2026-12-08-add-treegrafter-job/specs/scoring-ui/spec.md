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

- **WHEN** the user submits a sequence of 10,001 letters, or of 9,998 letters followed by `.*_`, 10,001 residues
- **THEN** the sequence field says it's longer than 10,000 residues, and no request is sent

#### Scenario: The most residues and a final stop, in the TreeGrafter form

- **WHEN** the user submits a sequence of 10,000 letters followed by `*`
- **THEN** no error is shown, and the request is sent

#### Scenario: Too long before normalising, in the TreeGrafter form

- **WHEN** the user submits `M` followed by 1,000,000 spaces
- **THEN** the sequence field says it's longer than 1,000,000 characters, and no request is sent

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

#### Scenario: A treegrafter error on no field

- **WHEN** the API answers 422 with an error whose `loc` is `["body", "treegrafter", "input", "species"]`
- **THEN** the form shows that error's message with the form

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

When the API accepts a TreeGrafter request with 202, the UI SHALL open `/jobs/{id}` for the new job. While the request is in flight, the submit action MUST be disabled. If the user has left the form's page by the time the request is accepted, the UI MUST stay where the user went. Following the form's own tab counts as leaving: it starts the form afresh, and the fresh form's submit action MAY be used while the earlier request is still in flight, so each submission starts a job of its own.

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

#### Scenario: A hit with no protein class or graft point

- **WHEN** the user opens the page of a succeeded `treegrafter` job whose placed hit has a `null` `protein_class`, or a `null` `graft_point`
- **THEN** the page says the graft point has no protein class, or that the graft point's ID isn't known, with no link and no empty or `null` value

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

The home page SHALL show the four services, in the tabs' order, each with what it does and a link to its form.

#### Scenario: The four services

- **WHEN** the user opens `/`
- **THEN** the page shows cSNP scoring, ID mapping, HMM scoring and TreeGrafter, with links to the cSNP, refmap, HMM scoring and TreeGrafter forms, and no "coming soon" mark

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

### Requirement: Job page at its own URL

The UI SHALL show a job at `/jobs/{id}`, loaded from `GET /api/v1/jobs/{id}`, so a reload or a shared link shows the same job. While the job is loading, the page MUST say so instead of showing an empty page. When the address changes from one job's page to another's, the page MUST show the new job, or say it's loading while the UI doesn't hold the new job yet, and MUST NOT show anything of the previous job, including the header's mark on its service's tab.

#### Scenario: Open a job's page

- **WHEN** the user opens `/jobs/{id}` for an existing job
- **THEN** the page first says the job is loading, then shows the job's service and status inside the app shell

#### Scenario: Reload a finished job

- **WHEN** the user reloads `/jobs/{id}` after the job has succeeded, before it expires
- **THEN** the page shows the same job, with the same result

#### Scenario: From one job's page to another's

- **WHEN** the page shows a succeeded `csnp` job at `/jobs/{a}`, and the address changes to `/jobs/{b}`, a `refmap` job, before the API has answered for `{b}`
- **THEN** the page says the job is loading and shows nothing of the `csnp` job, the header marks no service's tab as the job's, and then the page shows the `refmap` job with the ID mapping tab marked

#### Scenario: From one job's page to one that isn't found

- **WHEN** the page shows a `csnp` job at `/jobs/{a}`, and the address changes to `/jobs/{b}`, which the API answers with 404
- **THEN** the page says the job wasn't found, and the header marks no service's tab as the job's

### Requirement: A job the page can't show

When `GET /api/v1/jobs/{id}` answers with a job whose `service` or `status` this build of the UI doesn't know, as an API newer than the site can, the job page SHALL say it can't show the job and suggest reloading the site to get its latest version. It MUST NOT keep checking the job, and MUST NOT show a status, a result, or the unknown value. This requirement overrides what the other requirements ask of a job's page: for a job it can't show, the page offers no next step, the header marks no service's tab as the job's, and the page shows neither the job's service nor its status.

#### Scenario: A job of a service the page doesn't know

- **WHEN** the user opens a job's page and the API answers with a job whose `service` is `"future"`
- **THEN** the page says it can't show the job and suggests reloading the site, shows no status or result, and doesn't show "future"

#### Scenario: A status the page doesn't know

- **WHEN** the user opens a `csnp` job's page and the API answers with its `status` as `"paused"`
- **THEN** the page says it can't show the job and suggests reloading the site, and shows no status, result or "paused", no link to a new cSNP search, and no service; the header marks no service's tab as the job's

#### Scenario: No further checks of a job the page can't show

- **WHEN** the job page has said it can't show a job
- **THEN** the UI makes no further requests for that job while the page stays open

### Requirement: Start a tools check from the home page

The home page SHALL offer an action, secondary to the page's main content, that starts a `tools` job and opens that job's page. While the request to start it is in flight, the action MUST be disabled. If starting fails, the home page MUST say so, with no build details, and stay usable. If the user has left the home page by the time the job is accepted, the UI MUST stay where the user went. Following the home page's own link, the site's title, counts as leaving: it starts the home page afresh, and the fresh page's action MAY be used while the earlier request is still in flight, so each check started is a job of its own.

#### Scenario: Start a tools check

- **WHEN** the user chooses to check the scoring tools on the home page
- **THEN** a `tools` job is started and the UI shows `/jobs/{id}` for the new job

#### Scenario: While starting

- **WHEN** the user has chosen to check the scoring tools and the API hasn't answered yet
- **THEN** the action is disabled

#### Scenario: Starting fails

- **WHEN** the user chooses to check the scoring tools and the API answers with an error
- **THEN** the home page says the check couldn't be started, shows no build details, stays at `/`, and the action can be chosen again

#### Scenario: Leaving while the check starts

- **WHEN** the user chooses to check the scoring tools, opens `/csnp` before the API answers, and the API then answers 202
- **THEN** the UI stays at `/csnp`

#### Scenario: Following the site's title while the check starts

- **WHEN** the user chooses to check the scoring tools on the home page, follows the site's title before the API answers, and the API then answers 202
- **THEN** the UI stays on a fresh home page at `/`, with the action available again

### Requirement: Submitting a cSNP request opens its job

When the API accepts a cSNP request with 202, the UI SHALL open `/jobs/{id}` for the new job. While the request is in flight, the submit action MUST be disabled. If the user has left the form's page by the time the request is accepted, the UI MUST stay where the user went. Following the form's own tab counts as leaving: it starts the form afresh, and the fresh form's submit action MAY be used while the earlier request is still in flight, so each submission starts a job of its own.

#### Scenario: The API accepts the request

- **WHEN** the user submits a valid input and the API answers 202 with a `csnp` job
- **THEN** the UI shows `/jobs/{id}` for that job

#### Scenario: While submitting

- **WHEN** the user has submitted a valid input and the API hasn't answered yet
- **THEN** the submit action is disabled

#### Scenario: Leaving the cSNP form while the job starts

- **WHEN** the user submits a valid input, opens `/refmap` before the API answers, and the API then answers 202
- **THEN** the UI stays at `/refmap`

### Requirement: Submitting a refmap request opens its job

When the API accepts a refmap request with 202, the UI SHALL open `/jobs/{id}` for the new job. While the request is in flight, the submit action MUST be disabled. If the user has left the form's page by the time the request is accepted, the UI MUST stay where the user went. Following the form's own tab counts as leaving: it starts the form afresh, and the fresh form's submit action MAY be used while the earlier request is still in flight, so each submission starts a job of its own.

#### Scenario: The API accepts the request (refmap)

- **WHEN** the user submits a valid input and the API answers 202 with a `refmap` job
- **THEN** the UI shows `/jobs/{id}` for that job, headed as protein ID mapping

#### Scenario: While submitting the IDs

- **WHEN** the user has submitted a valid input and the API hasn't answered yet
- **THEN** the submit action is disabled

#### Scenario: Leaving the refmap form while the job starts

- **WHEN** the user submits a valid input, opens `/` before the API answers, and the API then answers 202
- **THEN** the UI stays at `/`

### Requirement: Submitting an hmmscore request opens its job

When the API accepts an HMM scoring request with 202, the UI SHALL open `/jobs/{id}` for the new job. While the request is in flight, the submit action MUST be disabled. If the user has left the form's page by the time the request is accepted, the UI MUST stay where the user went. Following the form's own tab counts as leaving: it starts the form afresh, and the fresh form's submit action MAY be used while the earlier request is still in flight, so each submission starts a job of its own.

#### Scenario: The API accepts the request (hmmscore)

- **WHEN** the user submits a valid sequence and the API answers 202 with an `hmmscore` job
- **THEN** the UI shows `/jobs/{id}` for that job, headed as HMM scoring

#### Scenario: While submitting the sequence

- **WHEN** the user has submitted a valid sequence and the API hasn't answered yet
- **THEN** the submit action is disabled

#### Scenario: Leaving the HMM scoring form while the job starts

- **WHEN** the user submits a valid sequence, opens `/refmap` before the API answers, and the API then answers 202
- **THEN** the UI stays at `/refmap`

## REMOVED Requirements

### Requirement: Services marked coming soon

**Reason**: The API scores all four services once TreeGrafter has its form, and the project's scope is these four (`CLAUDE.md`), so no service is left to mark. The mark, its badge and the coming-soon page would be code no page reaches.

**Migration**: None for users: every tab and home-page card leads to its form. A service added later, with a team decision on scope, brings back a mark of its own if it needs one.
