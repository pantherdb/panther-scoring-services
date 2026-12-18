# scoring-ui Specification

## Purpose

The web UI for PANTHER's scoring services (`hmmscore`, `refmap`, `csnp` and `treegrafter`): the app shell and pages through which users submit their input and read their results.

## Requirements

### Requirement: App shell with title

Every page SHALL be shown inside a shared app shell whose header displays the application title as a top-level heading.

#### Scenario: Title on the home page

- **WHEN** the user opens `/`
- **THEN** the header shows the application title as a heading

#### Scenario: Title on an unknown page

- **WHEN** the user opens a URL that matches no route
- **THEN** the header still shows the application title

### Requirement: Home page

The UI SHALL serve a home page at `/`.

#### Scenario: Open the home page

- **WHEN** the user opens `/`
- **THEN** the home page content is shown inside the app shell

### Requirement: Not-found page

The UI SHALL show a not-found page, with a link back to the home page, for any URL that matches no route. It MUST NOT show a blank page or an error.

#### Scenario: Unknown URL

- **WHEN** the user opens `/does-not-exist`
- **THEN** the page says it was not found and offers a link to `/`

#### Scenario: Back to home

- **WHEN** the user follows the link on the not-found page
- **THEN** the home page is shown

### Requirement: Usable on desktop and mobile widths

The app shell SHALL be usable at desktop and mobile viewport widths, with no horizontal scrolling of the page.

#### Scenario: Mobile viewport

- **WHEN** the user opens `/` on a mobile-width viewport
- **THEN** the title is visible and the page does not scroll horizontally

### Requirement: No build details on screen

The UI MUST NOT show build or environment details, such as ports, environment variables or commands, in any user-facing text, including the not-found page.

#### Scenario: Not-found page text

- **WHEN** the user opens a URL that matches no route
- **THEN** the page shows no port numbers, environment variable names or shell commands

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

### Requirement: Job status updates until the job finishes

While a job's status is `queued` or `running`, the job page SHALL show that status and keep checking the job, so the status shown follows the job without a reload. It MUST stop checking once the job has `succeeded` or `failed`.

#### Scenario: A job moves forward

- **WHEN** the user opens the page of a job that is `queued`, and the job then becomes `running`, then `succeeded`
- **THEN** the page shows each of those statuses in turn, and then the result, without a reload

#### Scenario: Checking stops when the job finishes

- **WHEN** the job page shows a job that has `succeeded` or `failed`
- **THEN** the UI makes no further requests for that job while the page stays open

### Requirement: Succeeded job shows its result with its versions

When a job has `succeeded`, the job page SHALL show its result in the form for its service, and the API, engine and tool versions the job reports, so the result can be traced to what produced it. For a `tools` job, the result is each tool with its version, in the order reported, and a tool with a `null` version MUST be shown as not available.

#### Scenario: A tools job succeeded

- **WHEN** the user opens the page of a `tools` job that has succeeded
- **THEN** the page shows each tool in the result with its version, in the order reported, and the job's API, engine and tool versions

#### Scenario: A tool is missing from the result

- **WHEN** the result of a succeeded `tools` job reports `epa-ng` with a `null` version
- **THEN** the page shows `epa-ng` as not available, and the other tools with their versions

### Requirement: Failed job shows its error

When a job has `failed`, the job page SHALL say that it failed and show the `detail` of the job's error. It MUST NOT show a result.

#### Scenario: A job failed

- **WHEN** the user opens the page of a job that has failed with an error whose `detail` is "The job failed."
- **THEN** the page says the job failed, shows "The job failed.", and shows no result

### Requirement: Job not found or expired

When `GET /api/v1/jobs/{id}` answers 404, because the id is unknown, malformed or the job has expired, the job page SHALL say the job wasn't found and may have expired, and offer a link to the home page. It MUST NOT keep checking the job.

#### Scenario: Unknown or malformed id

- **WHEN** the user opens `/jobs/not-a-job`
- **THEN** the page says the job wasn't found or has expired, and offers a link to `/`

#### Scenario: No further checks

- **WHEN** the job page has shown that a job wasn't found
- **THEN** the UI makes no further requests for that job while the page stays open

### Requirement: Job request failure

When a request for the job fails for any reason other than 404, the job page SHALL say the job couldn't be loaded and offer to try again. It MUST NOT show a status, a result, or build details such as ports, environment variable names, commands or file paths.

#### Scenario: The request fails

- **WHEN** the user opens a job's page and the API answers 500
- **THEN** the page says the job couldn't be loaded, offers to try again, and shows no status, result or build details

#### Scenario: Try again

- **WHEN** the request has failed, the API then answers normally, and the user chooses to try again
- **THEN** the page shows the job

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

### Requirement: cSNP form

The UI SHALL offer a cSNP scoring form at `/csnp`, linked from the home page. It MUST have a sequence box that takes plain residues or FASTA with one header, a substitutions box, and a species selector that starts as `HUMAN`. The selector MUST offer the species the API lists for cSNP, each shown by its name and its code, such as "Homo sapiens (HUMAN)", and none it doesn't list. Typing part of a name or of a code MUST narrow the options to the species that match, in any letter case. The selector MUST have a label, and MUST be usable with the keyboard alone. Whatever the selector shows, the request MUST send the species' code. An action MUST fill all three with the legacy website's example input.

#### Scenario: Open the form from the home page

- **WHEN** the user opens `/` and follows the link to cSNP scoring
- **THEN** the UI shows `/csnp`, with an empty sequence box, an empty substitutions box and the species "Homo sapiens (HUMAN)"

#### Scenario: Use the example

- **WHEN** the user has chosen another species and chooses to use an example on `/csnp`
- **THEN** the sequence box holds the legacy example's APOE sequence, the substitutions box holds `L46P`, `C130R`, `R163C` and `R176C`, and the species is "Homo sapiens (HUMAN)"

#### Scenario: The species the API lists

- **WHEN** the user opens the species selector
- **THEN** it offers each species the API lists, by name and code, and no other

#### Scenario: Search by name

- **WHEN** the user types `muscul` in the species selector and chooses the one option left
- **THEN** the species is "Mus musculus (MOUSE)"

#### Scenario: Search by code

- **WHEN** the user types `plaf7` in the species selector
- **THEN** the selector offers "Plasmodium falciparum (PLAF7)", and no species whose name or code doesn't contain `plaf7`

#### Scenario: With the keyboard

- **WHEN** the user moves to the species selector with Tab, types part of a name, picks an option with the arrow keys and confirms with Enter
- **THEN** the species is the one picked

#### Scenario: The code is sent

- **WHEN** the user chooses "Mus musculus (MOUSE)" and submits a valid input
- **THEN** the request's `species` is `MOUSE`

### Requirement: cSNP substitutions split on whitespace and commas

The UI SHALL split the substitutions box into the request's list of tokens at every run of whitespace and commas, spaces, tabs, new lines and commas alike and in any mix, in the order typed, dropping empty tokens. It MUST NOT split at any other character.

#### Scenario: Spaces, tabs and new lines

- **WHEN** the substitutions box holds `" L46P  C130R\tR163C\r\nR176C\n"`
- **THEN** the request's `substitutions` is `["L46P", "C130R", "R163C", "R176C"]`

#### Scenario: Commas

- **WHEN** the substitutions box holds `"L46P,C130R"`, or `"L46P, C130R,,R163C\n"`
- **THEN** the request's `substitutions` is `["L46P", "C130R"]`, or `["L46P", "C130R", "R163C"]`

#### Scenario: Other separators are part of a token

- **WHEN** the substitutions box holds `"L46P;C130R"`
- **THEN** the request's `substitutions` is `["L46P;C130R"]`

### Requirement: cSNP form checks the input before sending

Before sending, the cSNP form SHALL check the input against `scoring-input`'s cSNP rules: the sequence, the substitutions as split, each in `<residue><position><residue>` form once upper-cased, and the species. Once the species list has loaded, the species MUST be one of its codes; before then, or when the list couldn't be loaded, the form checks the species' shape only, and the API checks the rest. Each broken rule MUST be shown on its field, and no request MUST be sent while any is broken. The form MUST NOT reject an input that the rules accept.

#### Scenario: Empty form

- **WHEN** the user submits the form with the sequence and substitutions boxes empty
- **THEN** the sequence and substitutions fields each show an error, and no request is sent

#### Scenario: Two sequences

- **WHEN** the user submits a sequence with two FASTA headers
- **THEN** the sequence field shows an error, and no request is sent

#### Scenario: Too long

- **WHEN** the user submits a sequence of 50,001 residues, or 1,001 substitutions, or a substitution of 33 characters
- **THEN** the field it's in shows an error, and no request is sent

#### Scenario: Tokens that aren't substitutions

- **WHEN** the user submits the substitutions `L46P XYZ C130R G12|`
- **THEN** the substitutions field shows an error that names substitution 2, `XYZ`, and substitution 4, `G12|`, and no request is sent

#### Scenario: Not a species code

- **WHEN** the species list couldn't be loaded, and the user submits the species `human`, `HOMOSAPIENS` or an empty species
- **THEN** the species field shows an error, and no request is sent

#### Scenario: A species not in the list

- **WHEN** the species list couldn't be loaded, the user types the species `ZZZZZ`, the list then loads, and the user submits
- **THEN** the species field shows an error asking for a species from the list, and no request is sent

#### Scenario: A valid input is sent

- **WHEN** the user submits a FASTA sequence of 50,000 residues, the substitutions `L46P c130r G99999R`, and the species "Plasmodium falciparum (PLAF7)"
- **THEN** no field shows an error, and the request is sent with that sequence, `["L46P", "c130r", "G99999R"]` and `PLAF7`

### Requirement: Server field errors shown on their fields

When the API answers a cSNP request with a 422 validation problem, the form SHALL show each error's `msg` on the field its `loc` names, and keep the user's input. An error about one substitution MUST name it by its place and by the token as sent, taken from the form's own copy. An error whose `loc` names no field of the form MUST be shown with the form. The UI MUST NOT open a job page.

#### Scenario: The API rejects the species

- **WHEN** the user submits the form and the API answers 422 with an error whose `loc` is `["body", "csnp", "input", "species"]`
- **THEN** the species field shows that error's `msg`, the input is unchanged, and the UI stays at `/csnp`

#### Scenario: The API rejects one substitution

- **WHEN** the user submits the substitutions `L4P c13r G12V` and the API answers 422 with an error whose `loc` is `["body", "csnp", "input", "substitutions", 2]`
- **THEN** the substitutions field shows that error's `msg`, saying it's about substitution 3, `G12V`

#### Scenario: An error on no field

- **WHEN** the API answers 422 with an error whose `loc` is `["body", "csnp", "input", "organism"]`
- **THEN** the form shows that error's `msg` with the form

#### Scenario: Correcting a field

- **WHEN** a field shows an error from the API and the user edits that field
- **THEN** the field no longer shows the error

### Requirement: cSNP job not started

When the API answers a cSNP request with an error other than a 422 validation problem with field errors, the form SHALL say the job couldn't be started, in fixed text with no status code or build details, keep the user's input, stay at `/csnp`, and stay usable. No status, including 501, MUST get a message of its own.

#### Scenario: The API answers 500

- **WHEN** the user submits a valid input and the API answers 500
- **THEN** the form says the job couldn't be started, shows no status code or build details, stays at `/csnp`, and can be submitted again

#### Scenario: The API answers 501

- **WHEN** the user submits a valid input and the API answers 501
- **THEN** the form says the job couldn't be started, as for any other error, the sequence, substitutions and species are unchanged, and the UI stays at `/csnp`

### Requirement: An unreachable scoring service is named as such

When a request to start or load a job gets no answer from the API (the network fails, or what answers isn't the API: the development proxy with no API behind it, or a server answering 502, 503 or 504), the cSNP form, the tools check and the job page SHALL say that the scoring service can't be reached, in fixed text with no status code or build details, instead of the message for an error from the API. The user's input MUST be kept, and the action MUST be possible to try again.

#### Scenario: The network fails while submitting the cSNP form

- **WHEN** the user submits a valid cSNP input and the request fails with a network error
- **THEN** the form says the scoring service can't be reached, keeps the input, stays at `/csnp`, and can be submitted again

#### Scenario: The development proxy has no API behind it

- **WHEN** the user clicks the tools check and the answer is a 500 without problem details
- **THEN** the home page says the scoring service can't be reached, and the button can be clicked again

#### Scenario: The job page can't reach the API

- **WHEN** the job page loads a job and the request fails with a network error
- **THEN** the page says the scoring service can't be reached, shows no status code or build details, and offers to try again

#### Scenario: An error from the API is not called unreachable

- **WHEN** the API itself answers 500 with problem details
- **THEN** the UI says the job couldn't be started or loaded, not that the service can't be reached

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

### Requirement: cSNP results on the job page

When a `csnp` job has succeeded, the job page SHALL show its PANTHER family, or say there is no PANTHER family when `family` is `null`, and a table with one row per score, in the order given: the substitution, the age in millions of years, the message, and the pDel, each exactly as the API gives it. A `null` age or pDel MUST be shown as empty, not as zero. The job's versions MUST be shown with it, including the PANTHER release of its data, as the job reports it.

#### Scenario: A scored job

- **WHEN** the user opens the page of a succeeded `csnp` job whose family is `PTHR00000`
- **THEN** the page shows `PTHR00000`, each score's substitution, age, message and pDel in the order given, and the job's API, engine, tool and data versions

#### Scenario: A substitution that wasn't scored

- **WHEN** a score has the message "Not scored: Invalid substitution", a `null` age and a `null` pDel
- **THEN** its row shows the substitution and that message, and shows its age and pDel as empty

#### Scenario: No family

- **WHEN** the user opens the page of a succeeded `csnp` job whose family is `null`
- **THEN** the page says there is no PANTHER family, and still shows the scores

#### Scenario: The job's own data version

- **WHEN** the user opens the page of a succeeded `csnp` job whose versions report cSNP's data as PANTHER 8, while the API now reports PANTHER 9
- **THEN** the job's versions show PANTHER 8, not PANTHER 9

#### Scenario: Real scores

- **WHEN** the user submits the release sample's protein P26439 with the substitutions `A10E G15D S213G` to the API with the cSNP data sample
- **THEN** the job page shows `PTHR10366` and the rows `A10E` 220 "possibly damaging" 0.50, `G15D` 4200 "probably damaging" 0.95 and `S213G` 91 "probably benign" 0.19

### Requirement: Mock data is marked on every page

When the UI runs on mocked API answers instead of the scoring service, every page SHALL show, in the app shell, a banner saying that the data is mock data and that nothing on the page comes from the scoring service. The banner MUST stay in view while the page scrolls, MUST be a named region that assistive technologies list with the page's landmarks, and MUST fit mobile widths with no horizontal scrolling of the page.

#### Scenario: Home page on mocks

- **WHEN** the UI runs on mocked answers and the user opens `/`
- **THEN** the page shows a region named as mock data, whose text says the data is mock data and doesn't come from the scoring service

#### Scenario: Form, job and not-found pages on mocks

- **WHEN** the UI runs on mocked answers and the user opens `/csnp`, a job's page at `/jobs/{id}`, or a URL that matches no route
- **THEN** each page shows the mock data region

#### Scenario: Scrolled to the end of a page

- **WHEN** the UI runs on mocked answers and the user scrolls to the end of a job's page
- **THEN** the mock data region is still in view

#### Scenario: Mobile width

- **WHEN** the UI runs on mocked answers and the user opens `/` on a mobile-width viewport
- **THEN** the mock data region is visible and the page does not scroll horizontally

#### Scenario: Not a build detail

- **WHEN** the page shows the mock data region
- **THEN** its text contains no port numbers, environment variable names, shell commands or file paths

### Requirement: No mock data with the real API

When the UI calls the scoring service, it MUST NOT show the mock data banner on any page. A production build MUST contain neither the banner's text nor the code that mocks the API.

#### Scenario: Against the real API

- **WHEN** the UI calls the scoring service and the user opens `/`, `/csnp` or a URL that matches no route
- **THEN** no page shows the mock data region

#### Scenario: The production build

- **WHEN** the production build is made
- **THEN** none of its files contains the banner's text or the API mocking library

### Requirement: cSNP species list unavailable

While the species list loads, the cSNP form SHALL say so in the species field. If the list can't be loaded, the form MUST stay usable: it MUST offer a box for a species code instead, keeping the species chosen so far, say in fixed text that the list couldn't be loaded, with no status code or build details, and offer to load the list again. When the list then loads, the form MUST offer the selector, keeping the species if it is in the list.

#### Scenario: Loading

- **WHEN** the user opens `/csnp` and the species list hasn't loaded yet
- **THEN** the species field says the species are loading, and the sequence and substitutions boxes can be filled

#### Scenario: The list fails to load

- **WHEN** the user opens `/csnp` and the API answers the species list with an error
- **THEN** the species field is a box holding `HUMAN`, the form says the species list couldn't be loaded, shows no status code or build details, and offers to try again

#### Scenario: Submitting without the list

- **WHEN** the species list couldn't be loaded, and the user types the species `MOUSE` and submits a valid input
- **THEN** the request is sent with the species `MOUSE`

#### Scenario: Trying again

- **WHEN** the species list couldn't be loaded, the user typed `MOUSE`, and chooses to try again, and the list now loads
- **THEN** the species field is the selector, showing "Mus musculus (MOUSE)"

### Requirement: refmap form

The UI SHALL offer a refmap form at `/refmap`, linked from the home page. It MUST have a box for protein IDs, an organism selector that starts empty, and a count of the IDs that will be sent. The selector MUST offer the organisms the API lists for refmap, each shown by its name and its code, such as "Endocarpon pusillum (ENDPU)", and none it doesn't list. Typing part of a name or of a code MUST narrow the options to the organisms that match, in any letter case. The selector MUST have a label, MUST be usable with the keyboard alone, and MUST stay responsive with every organism listed. Whatever the selector shows, the request MUST send the organism's code. An action MUST fill both fields with an example from the mapping data's own test list: six `ENDPU` IDs and the organism `ENDPU`.

#### Scenario: Open the form from the home page (refmap)

- **WHEN** the user opens `/` and follows the link to protein ID mapping
- **THEN** the UI shows `/refmap`, with an empty IDs box, no organism chosen, and no IDs counted

#### Scenario: Use the example (refmap)

- **WHEN** the user chooses to use an example on `/refmap`
- **THEN** the IDs box holds `U1G4Q5`, `U1GCA1`, `U1HRR6`, `U1GLV9`, `U1GJ40` and `U1HQ27`, one per line, the organism is "Endocarpon pusillum (ENDPU)", and the form says 6 IDs will be sent

#### Scenario: The organisms the API lists

- **WHEN** the user opens the organism selector
- **THEN** it offers each organism the API lists, by name and code, and no other

#### Scenario: Search an organism by name

- **WHEN** the user types `pusill` in the organism selector and chooses "Endocarpon pusillum (ENDPU)"
- **THEN** the organism is "Endocarpon pusillum (ENDPU)"

#### Scenario: Search an organism by code

- **WHEN** the user types `eco57` in the organism selector
- **THEN** the selector offers the organism whose code is `ECO57`, and no organism whose name or code doesn't contain `eco57`

#### Scenario: The organism's code is sent

- **WHEN** the user chooses "Endocarpon pusillum (ENDPU)" and submits valid IDs
- **THEN** the request's `organism` is `ENDPU`

### Requirement: refmap IDs split by line, first column

The UI SHALL read each line of the IDs box up to its first tab, and split what's before the tab at every run of whitespace and commas, dropping empty pieces. The IDs MUST be sent as typed, in order, repeats included: not trimmed further, case-changed or de-duplicated. The form MUST say on how many lines something after a tab was left out.

#### Scenario: One per line, and lists on a line

- **WHEN** the IDs box holds `"P04217\r\nP01023, P02649  P04637\n\n"`
- **THEN** the request's `ids` is `["P04217", "P01023", "P02649", "P04637"]`

#### Scenario: Kept as typed

- **WHEN** the IDs box holds `"P04217 p04217 P04217 P04217-2"`
- **THEN** the request's `ids` is `["P04217", "p04217", "P04217", "P04217-2"]`

#### Scenario: A second column

- **WHEN** the IDs box holds `"P04217\t1.5\nP01023\t0.2"`
- **THEN** the request's `ids` is `["P04217", "P01023"]`, and the form says the first column was read on 2 lines

### Requirement: refmap IDs loaded from a text file

The refmap form SHALL let the user load a text file into the IDs box, read in the browser and never uploaded, replacing the box's text. The loaded text MUST be split, counted and checked as typed text is. A file larger than 10 MB, or one that can't be read, MUST NOT change the box, and the IDs field MUST say why in fixed text.

#### Scenario: A file of IDs

- **WHEN** the user loads a text file holding `"P04217\nP01023\tA1BG"`
- **THEN** the IDs box holds that text, the form says 2 IDs will be sent, and nothing is sent until the user submits

#### Scenario: A file too large

- **WHEN** the user loads a file of more than 10 MB
- **THEN** the IDs field says the file is larger than 10 MB, and the box keeps its text

### Requirement: refmap form checks the input before sending

Before sending, the refmap form SHALL check the input against `scoring-input`'s refmap rules: the organism and the IDs as split. Once the organism list has loaded, the organism MUST be one of its codes; before then, or when the list couldn't be loaded, the form checks the trimmed organism's shape only, and the API checks the rest. Each broken rule MUST be shown on its field, and no request MUST be sent while any is broken. An ID that breaks the rules MUST be named by its place in the list, its line and as typed, at most ten, then a count. The form MUST NOT reject an input the rules accept.

#### Scenario: Empty form (refmap)

- **WHEN** the user submits the form with no IDs and no organism
- **THEN** the IDs and organism fields each show an error, and no request is sent

#### Scenario: Too many IDs

- **WHEN** the user submits 100,001 IDs
- **THEN** the IDs field says at most 100,000 can be sent, and no request is sent

#### Scenario: IDs that aren't IDs

- **WHEN** the user submits the IDs `"P04217\nP0é4217\nP04217 <65 characters>"`
- **THEN** the IDs field names ID 2 on line 2, `P0é4217`, and ID 4 on line 3, the start of the long one, and no request is sent

#### Scenario: Not an organism code

- **WHEN** the organism list couldn't be loaded, and the user submits the organism `endpu`, `ENDOCARPON` or `../x`
- **THEN** the organism field shows an error that doesn't quote it, and no request is sent

#### Scenario: An organism not in the list

- **WHEN** the organism list couldn't be loaded, the user types the organism `HUMAN`, the list then loads, and the user submits
- **THEN** the organism field shows an error asking for an organism from the list, and no request is sent

#### Scenario: A valid input is sent (refmap)

- **WHEN** the user submits 100,000 IDs of up to 64 printable ASCII characters, in any case, and the organism "Endocarpon pusillum (ENDPU)"
- **THEN** no field shows an error, and the request is sent with those IDs and `ENDPU`

#### Scenario: A typed organism is trimmed

- **WHEN** the organism list couldn't be loaded, and the user submits valid IDs and the organism ` ENDPU `
- **THEN** the request is sent with `ENDPU`

### Requirement: refmap server field errors shown on their fields

When the API answers a refmap request with a 422 validation problem, the form SHALL show each error's `msg` on the field its `loc` names, and keep the user's input. An error about one ID MUST name it by its place, its line and the ID as sent, taken from the form's own copy. An error whose `loc` names no field of the form MUST be shown with the form. The UI MUST NOT open a job page.

#### Scenario: The API rejects the organism

- **WHEN** the API answers 422 with an error whose `loc` is `["body", "refmap", "input", "organism"]`
- **THEN** the organism field shows that error's `msg`, both boxes are unchanged, and the UI stays at `/refmap`

#### Scenario: The API rejects one ID

- **WHEN** the user submits the IDs `"P04217\np04217, P01023"` and the API answers 422 with an error whose `loc` is `["body", "refmap", "input", "ids", 2]`
- **THEN** the IDs field shows that error's `msg`, saying it's about ID 3, `P01023`, on line 2

#### Scenario: An error on no field (refmap)

- **WHEN** the API answers 422 with an error whose `loc` is `["body", "refmap", "input", "fileContents"]`
- **THEN** the form shows that error's `msg` with the form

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

### Requirement: refmap results on the job page

When a `refmap` job has succeeded, the job page SHALL say which organism the IDs were mapped against, by its name and code when the organism list has loaded and by its code otherwise, how many IDs it has, how many have a PANTHER ID and how many have none, and show a table with one row per mapping, in the order given: its place counted from 1, the ID, and the PANTHER ID exactly as the API gives it, or "No PANTHER ID" for `null`. The job's versions MUST be shown with it.

#### Scenario: A mapped job

- **WHEN** the user opens the page of a succeeded `refmap` job for `ENDPU` whose mappings are `U1G4Q5` to `PTHR11360:SF130`, `U1HQ27` to `null`, and `U1G4Q5` to `PTHR11360:SF130`
- **THEN** the page says the IDs were mapped against "Endocarpon pusillum (ENDPU)", says 3 IDs, 2 with a PANTHER ID and 1 with none, shows the three rows in that order, and shows the job's API, engine and tool versions, and its refmap data as PANTHER 19

#### Scenario: The organism without the list

- **WHEN** the user opens the page of a succeeded `refmap` job for `ENDPU` and the organism list can't be loaded
- **THEN** the page says the IDs were mapped against `ENDPU`, and shows the mappings

#### Scenario: Still running

- **WHEN** the user opens the page of a running `refmap` job
- **THEN** the page shows no mappings table

### Requirement: refmap results a page at a time

The refmap results table SHALL show at most 100 rows at once, with controls to move between pages and a note of which rows are shown, so that a job of 100,000 mappings stays responsive. The page MUST NOT scroll sideways at mobile widths.

#### Scenario: Moving between pages

- **WHEN** a succeeded `refmap` job has 250 mappings and the user goes to page 3
- **THEN** the table shows rows 201 to 250

#### Scenario: The largest job

- **WHEN** a succeeded `refmap` job has 100,000 mappings and the user goes to the last page
- **THEN** the table shows rows 99,901 to 100,000, and the page does not scroll sideways

### Requirement: refmap mappings download

The refmap results SHALL offer every mapping as a tab-separated file, built in the browser: a header line `id` and `panther_id`, then one line per mapping in the order given, with an empty `panther_id` for `null`. The file MUST be named after the job.

#### Scenario: Downloading

- **WHEN** the user downloads the mappings of a job whose mappings are `P04217` to `PTHR00000:SF4` and `P38398` to `null`
- **THEN** the file is `panther-id-mapping-<job id>.tsv` and holds `"id\tpanther_id\nP04217\tPTHR00000:SF4\nP38398\t\n"`

#### Scenario: Every page

- **WHEN** a job has 150 mappings and the table shows its first page
- **THEN** the downloaded file has a line for each of the 150

### Requirement: A page that fails to render keeps the shell

When rendering a page throws, the UI SHALL replace only that page with an error page inside the app shell, with fixed text and a link to the home page; the header and footer MUST stay. When the shell itself throws, the UI MUST show the header with the same error page. The error page MUST NOT show the error, its stack, build details, or React Router's own error screen.

#### Scenario: A page throws

- **WHEN** the user opens `/` and rendering the home page throws
- **THEN** the page shows the header, a fixed error message, a link to `/` and the footer's versions, and no error text, stack trace or React Router developer screen

#### Scenario: The shell throws

- **WHEN** the user opens `/` and rendering the footer throws
- **THEN** the page shows the header, a fixed error message and a link to `/`, and no error text, stack trace or React Router developer screen

#### Scenario: Going home from the error page

- **WHEN** a page has failed to render and the user follows the link home, where the home page renders
- **THEN** the UI shows `/` with the home page

### Requirement: Field text meets WCAG AA contrast

A form field's description and its error message SHALL each have a contrast ratio of at least 4.5:1 against the page's background (WCAG 2.1, 1.4.3), and MUST take their colours from the project's colour tokens, not from Mantine's defaults.

#### Scenario: Description and error on the cSNP form

- **WHEN** the user opens `/csnp`, and submits the empty form
- **THEN** the protein sequence field's description and its error each have a contrast ratio of at least 4.5:1 against the page's background

### Requirement: The site built in a container

The repository SHALL build the site in a container from `frontend/` alone, on any machine with Docker and no Node. It MUST be the production build, and the build MUST fail if the result contains the API mocking library or the mock data banner. The base path and the API's URL MUST be build arguments with the same defaults as `npm run build`. A CA certificate MAY be given to the build, for a network that re-signs TLS, and MUST NOT be kept in the image.

#### Scenario: The defaults

- **WHEN** the image is built with no build arguments
- **THEN** the site is served at `/`, and calls the relative `/api/v1`

#### Scenario: Behind a network that re-signs TLS

- **WHEN** the image is built on a network that re-signs TLS, with that network's CA certificate given to the build
- **THEN** the dependencies install, and the image holds no copy of the certificate

#### Scenario: A base path

- **WHEN** the image is built with the base path `/scoring/`
- **THEN** the asset URLs in the built `index.html` start with `/scoring/`

### Requirement: The built files without a server

The build SHALL be able to write the built files to a folder on the host, for a web server that's already running, with the same files the web image serves.

#### Scenario: Write the files

- **WHEN** the files are written to a folder with the documented command
- **THEN** the folder holds `index.html`, `404.html` and the `assets` folder, and nothing else from the build

### Requirement: The web image serves the site and forwards the API

The web image SHALL serve the site on port 8080 as a user other than root. A path that isn't a file MUST get `index.html`. Requests under `/api/` MUST be forwarded to the API at an address set when the container starts, `http://api:8000` by default, with bodies up to the API's own limit, and with the host and scheme the request came with. A replaced API container MUST be reached without restarting the web image. Assets MUST be cached for a long time, and `index.html` revalidated on each load.

#### Scenario: A deep link

- **WHEN** a client requests `/jobs/{id}` from the web image
- **THEN** it gets `index.html` with status 200

#### Scenario: The API through the site

- **WHEN** a client requests `/api/v1/health` from the web image
- **THEN** the request reaches the API, and the API's answer comes back

#### Scenario: The API's container replaced

- **WHEN** the API's container is replaced by one with the same name and a new address, while the web image runs
- **THEN** within seconds, requests to `/api/` reach the new container, with no restart of the web image

#### Scenario: Forwarded by a front end

- **WHEN** a front end that ended HTTPS forwards a request under `/api/` with `X-Forwarded-Proto: https`
- **THEN** the API receives `X-Forwarded-Proto: https` and the request's own `Host`

#### Scenario: Caching

- **WHEN** a client requests an asset, then `/`
- **THEN** the asset's response may be cached for a year, and the page's must be revalidated

### Requirement: The site and the API with one command

A developer or the server SHALL be able to start the web image with the API image with one documented command from the repository root. The site MUST then answer at `http://localhost:8080`, and its API calls MUST reach that API.

#### Scenario: Start both

- **WHEN** the documented command is run from a fresh clone
- **THEN** `http://localhost:8080/` serves the site, and `http://localhost:8080/api/v1/health` returns status 200

### Requirement: The title links home

The application title in the header SHALL be a link to the home page, on every page.

#### Scenario: From a form

- **WHEN** the user is on `/csnp` and follows the title
- **THEN** the home page is shown

### Requirement: Service tabs

The header SHALL list the four services on every page but the root error page, in this order: cSNP scoring, ID mapping, HMM scoring, TreeGrafter. Each MUST link to its service's page. The tab of the page being shown MUST be marked as the current page, however the router matches its path. On a phone-width screen the tabs MUST NOT make the page scroll sideways.

#### Scenario: On a form

- **WHEN** the user opens `/csnp`
- **THEN** the header lists the four services in order, and cSNP scoring is marked as current

#### Scenario: On a job's page

- **WHEN** the user opens the page of a `csnp` job
- **THEN** cSNP scoring is marked as current, but not as the current page, since its link leads to the form

#### Scenario: A path the router matches loosely

- **WHEN** the user opens `/csnp/` or `/CSNP`
- **THEN** cSNP scoring is marked as the current page

#### Scenario: The root error page

- **WHEN** the layout fails to render and the root error page is shown
- **THEN** its header has the title and no service tabs

#### Scenario: Following a tab

- **WHEN** the user follows the ID mapping tab
- **THEN** the refmap form is shown, and ID mapping is marked as current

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

### Requirement: Edit and resubmit

When a job was submitted from the same browser tab, its page SHALL offer to edit and resubmit it: the service's form opens filled in with the input as it was typed, says so, and starts a new job when submitted. The input MUST be kept in that tab's session storage and nowhere else; a job opened from a shared link or a new tab MUST NOT offer it. The offer MUST appear only when the kept input fills every box of the form. The note MUST show only while the form holds that input.

#### Scenario: Edit a cSNP job

- **WHEN** the user submits the cSNP form, then follows "Edit and resubmit" on the job's page
- **THEN** the cSNP form shows the same sequence, substitutions and species as typed, and says it was filled in from the earlier job

#### Scenario: The tab or the example after editing

- **WHEN** the user follows "Edit and resubmit", then follows the service's tab, or uses the example
- **THEN** from the tab, the form is empty, with no note; from the example, the form holds the example, with no note

#### Scenario: An input kept before a box was added

- **WHEN** the kept input lacks a box the form has now
- **THEN** the job's page offers no "Edit and resubmit"

#### Scenario: A shared link

- **WHEN** the user opens a job's page that wasn't submitted from this tab
- **THEN** the page offers no "Edit and resubmit"

### Requirement: The API docs open in a new tab

The footer's link to the API's docs SHALL open in a new tab, without giving the docs a reference back to the app's page, and its accessible name MUST say that it opens in a new tab.

#### Scenario: The link

- **WHEN** the UI calls the scoring service and shows the footer
- **THEN** the API docs link opens in a new tab, and its accessible name says so

### Requirement: refmap organism list unavailable

While the organism list loads, the refmap form SHALL say so in the organism field. If the list can't be loaded, the form MUST stay usable: it MUST offer a box for an organism code instead, keeping the organism chosen so far, say in fixed text that the list couldn't be loaded, with no status code or build details, and offer to load the list again. When the list then loads, the form MUST offer the selector, keeping the organism if it is in the list.

#### Scenario: Loading the organisms

- **WHEN** the user opens `/refmap` and the organism list hasn't loaded yet
- **THEN** the organism field says the organisms are loading, and the IDs box can be filled

#### Scenario: The organism list fails to load

- **WHEN** the user opens `/refmap` and the API answers the organism list with an error
- **THEN** the organism field is an empty box, the form says the organism list couldn't be loaded, shows no status code or build details, and offers to try again

#### Scenario: Submitting without the organism list

- **WHEN** the organism list couldn't be loaded, and the user types the organism `ENDPU` and submits valid IDs
- **THEN** the request is sent with the organism `ENDPU`

#### Scenario: Trying the organism list again

- **WHEN** the organism list couldn't be loaded, the user typed `ENDPU`, and chooses to try again, and the list now loads
- **THEN** the organism field is the selector, showing "Endocarpon pusillum (ENDPU)"

### Requirement: refmap submit failures

When the API can't be reached, the refmap form SHALL say so, as the cSNP form does; when it answers with any other error than a 422 validation problem, it MUST say the job couldn't be started. Neither message MUST show a status code or build details. The form MUST keep the user's input, stay at `/refmap`, and stay usable.

#### Scenario: The API answers 500 (refmap)

- **WHEN** the user submits a valid input and the API answers 500 with problem details
- **THEN** the form says the job couldn't be started, with no status code or build details, and both fields are unchanged

#### Scenario: The network fails (refmap)

- **WHEN** the user submits a valid input and the request fails with a network error
- **THEN** the form says the scoring service can't be reached, and keeps the input

### Requirement: hmmscore form

The UI SHALL offer an HMM scoring form at `/hmmscore`, linked from the home page and from the HMM scoring tab. It MUST have one box for a protein sequence, as plain residues or FASTA with one header line, and an action that fills it with the legacy help page's example, human APOE, with no header.

#### Scenario: Open the form from the home page (hmmscore)

- **WHEN** the user opens `/` and follows the link to HMM scoring
- **THEN** the UI shows `/hmmscore`, with an empty sequence box

#### Scenario: Use the example (hmmscore)

- **WHEN** the user chooses to use an example on `/hmmscore`
- **THEN** the sequence box holds the 317 residues of human APOE that start `MKVLWAALLVTFLAGCQAKV`, in lines of 35 as the help page shows them

### Requirement: hmmscore form checks the input before sending

Before sending, the HMM scoring form SHALL check the sequence against `scoring-input`'s hmmscore rules, with the most residues the API's setting allows, 10,000; the API checks the server's own limit. Letters are A to Z, in either case. Every character but a final `*` counts as a residue. A broken rule MUST be shown on the sequence field, without quoting the sequence, and no request MUST be sent. The form MUST NOT reject a sequence the rules accept.

#### Scenario: Empty hmmscore form

- **WHEN** the user submits the HMM scoring form with no sequence, with only a FASTA header, or with no letters, such as a header and a lone `*`, or `.~`
- **THEN** the sequence field says the sequence has no residues, and no request is sent

#### Scenario: Two sequences in the hmmscore form

- **WHEN** the user submits `">one\nMKV\n>two\nMKV"`
- **THEN** the sequence field says to submit one protein, and no request is sent

#### Scenario: Past the most residues in the hmmscore form

- **WHEN** the user submits a sequence of 10,001 letters, or of 9,998 letters followed by `.*~`, 10,001 residues
- **THEN** the sequence field says it's longer than 10,000 residues, and no request is sent

#### Scenario: The most residues and a final stop

- **WHEN** the user submits a sequence of 10,000 letters followed by `*`
- **THEN** no error is shown, and the request is sent

#### Scenario: Too long before normalising, in the hmmscore form

- **WHEN** the user submits `M` followed by 1,000,000 spaces
- **THEN** the sequence field says it's longer than 1,000,000 characters, and no request is sent

#### Scenario: A character hmmscan doesn't read, in the hmmscore form

- **WHEN** the user submits `MKV1L`, `MKV-L`, `MKV+L`, `MKV>LW` or `MKVÄL`
- **THEN** the sequence field says which characters a sequence may hold, without quoting it, and no request is sent

#### Scenario: The other characters hmmscan reads, in the hmmscore form

- **WHEN** the user submits `"mkvbjouxz*\n"`, `MKV*L`, `MKV.L`, `MKV_L`, `MKV~L` or `MKVL**`
- **THEN** no error is shown, and the request is sent with that sequence as typed

#### Scenario: A valid sequence is sent for hmmscore

- **WHEN** the user submits `">sp|P02649|APOE_HUMAN\nmkvl waal\n"`
- **THEN** no error is shown, and the request is sent with `service` `hmmscore` and the sequence as typed, which the API normalises

### Requirement: hmmscore server field errors shown on the sequence

When the API answers an HMM scoring request with 422, the form SHALL show each error whose `loc` names `sequence` on the sequence field, with the API's message, and any other error with the form. Editing the sequence MUST clear its server error.

#### Scenario: Past the server's residue limit

- **WHEN** the user submits a sequence of 5,001 residues and the API answers 422 with an error on `["body", "hmmscore", "input", "sequence"]` that names the server's limit of 5,000 residues
- **THEN** the sequence field shows that message, and the sequence is unchanged

#### Scenario: An hmmscore error on no field

- **WHEN** the API answers 422 with an error whose `loc` is `["body", "hmmscore", "input", "opType"]`
- **THEN** the form shows that error's message with the form

### Requirement: hmmscore submit failures

When the API answers an HMM scoring request with 503 and problem details, the form SHALL say HMM scoring is busy, and when to try again from `Retry-After`, or in a few minutes without it. When the API can't be reached, it MUST say so; for any other error but a 422 or 503, that the job couldn't be started. No message MUST show a status code or build details. The form MUST keep the sequence, stay at `/hmmscore`, and stay usable.

#### Scenario: The API is busy (hmmscore)

- **WHEN** the user submits a valid sequence and the API answers 503 with problem details and `Retry-After: 30`
- **THEN** the form says HMM scoring is busy and to try again in about 30 seconds, with no status code, and the sequence is unchanged

#### Scenario: The API answers 500 (hmmscore)

- **WHEN** the user submits a valid sequence and the API answers 500 with problem details
- **THEN** the form says the job couldn't be started, with no status code or build details

#### Scenario: The API answers 501 (hmmscore)

- **WHEN** the user submits a valid sequence and the API answers 501 with problem details, as an API from before this change did
- **THEN** the form says the job couldn't be started, with no status code, and keeps the sequence

#### Scenario: A 501 from something in between (hmmscore)

- **WHEN** the user submits a valid sequence and the answer is 501 with no problem-details body
- **THEN** the form says the scoring service can't be reached, and keeps the sequence

#### Scenario: The network fails (hmmscore)

- **WHEN** the user submits a valid sequence and the request fails with a network error
- **THEN** the form says the scoring service can't be reached, and keeps the sequence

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

### Requirement: hmmscore results on the job page

When an `hmmscore` job has succeeded with a hit, the job page SHALL show the hit's PANTHER ID, linking to its page on pantherdb.org, its name, its E-value and its bit score, each exactly as the API gives it, and the alignment. With a `null` hit, the page MUST say there were no hits to PANTHER for the sequence. The job's versions MUST be shown with it, its hmmscore data among them.

#### Scenario: A job with a hit

- **WHEN** the user opens the page of a succeeded `hmmscore` job whose hit is `PTHR00000:SF1`, named "MOCK FAMILY", with E-value `7e-131` and score `439.0`
- **THEN** the page shows `PTHR00000:SF1`, "MOCK FAMILY", `7e-131` and `439.0`, the alignment, and the job's API, engine and tool versions, and its hmmscore data as PANTHER 19

#### Scenario: A job with no hit

- **WHEN** the user opens the page of a succeeded `hmmscore` job whose `hit` is `null`
- **THEN** the page says there were no hits to PANTHER for the sequence, and shows no alignment

#### Scenario: A running hmmscore job

- **WHEN** the user opens the page of a running `hmmscore` job
- **THEN** the page shows no hit and no alignment

### Requirement: hmmscore family link opens in a new tab

The link from an `hmmscore` hit's PANTHER ID SHALL go to pantherdb.org's family page for that ID, encoded in the query, and open in a new tab, without giving that page a reference back to the app's page. Its accessible name MUST say that it opens in a new tab.

#### Scenario: The family link

- **WHEN** the page shows a hit whose PANTHER ID is `PTHR00000:SF1`
- **THEN** the ID links to pantherdb.org's family page with `clsAccession` `PTHR00000:SF1`, encoded, in a new tab, and its accessible name says so

### Requirement: hmmscore alignment as text

The job page SHALL show an `hmmscore` hit's alignment as monospaced text, exactly as the API gives it, with its line breaks and spaces kept and no line wrapped. A long line MUST scroll within the alignment's own box, so the page doesn't scroll sideways at mobile widths. The box MUST be reachable with the keyboard, with a name, so it can be scrolled without a pointer.

#### Scenario: Columns kept

- **WHEN** a hit's alignment has lines whose residues line up in columns
- **THEN** the page shows them lined up, each line unwrapped

#### Scenario: A long alignment on a phone

- **WHEN** the user opens the page of an `hmmscore` job whose alignment has lines of 200 characters, at mobile width
- **THEN** the alignment scrolls sideways within its box, and the page does not

#### Scenario: The alignment from the keyboard

- **WHEN** the user moves through the job page with the Tab key
- **THEN** the alignment's box takes the focus, named as the alignment, and the arrow keys scroll it

### Requirement: An hmmscore job past its time limit on the job page

When an `hmmscore` job has failed past its time limit, with an `error` of status 503, the job page SHALL show the error's `detail` and no result, as for any failed job, and MUST NOT say that the scoring service can't be reached, nor show a status code.

#### Scenario: A job past its time limit

- **WHEN** the user opens the page of an `hmmscore` job that failed with status 503 and the `detail` "The search took longer than this service allows. The server may be busy: try again later, or with a shorter sequence."
- **THEN** the page says the job failed, shows that `detail`, shows no hit or alignment, and doesn't say the scoring service can't be reached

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

### Requirement: The API's address set at build time

The UI SHALL call the scoring service at the API URL set when it's built, followed by `/api/v1`. When no API URL is set, it MUST call the relative `/api/v1` on its own origin.

#### Scenario: No API URL

- **WHEN** the UI is built with no API URL, or an empty one
- **THEN** every API call goes to `/api/v1` on the UI's own origin

#### Scenario: An API URL

- **WHEN** the UI is built with the API URL `https://api.example.org`
- **THEN** every API call goes to `https://api.example.org/api/v1`

#### Scenario: A trailing slash

- **WHEN** the UI is built with the API URL `https://api.example.org/`
- **THEN** every API call goes to `https://api.example.org/api/v1`

### Requirement: Served under a base path

The UI SHALL work when served under a base path set when it's built, such as `/panther-scoring-services/`: its assets, its routes and its links MUST all include that path. With no base path set, it MUST be served at `/`.

#### Scenario: The home page

- **WHEN** the UI is built with the base path `/panther-scoring-services/` and the user opens `/panther-scoring-services/`
- **THEN** the home page is shown, and its assets load from under `/panther-scoring-services/`

#### Scenario: A page under the base path

- **WHEN** the user opens `/panther-scoring-services/csnp`
- **THEN** the cSNP form is shown, not the not-found page

#### Scenario: The not-found page links home

- **WHEN** the user opens `/panther-scoring-services/does-not-exist` and follows its link home
- **THEN** the link points at `/panther-scoring-services/`, and the home page is shown

### Requirement: Deep links survive a reload on a static host

Every build SHALL include a `404.html` identical to its `index.html`, so a static host that serves `404.html` for an unknown path, such as GitHub Pages, starts the app at any of its URLs.

#### Scenario: A reload of a job's page

- **WHEN** the user reloads `/panther-scoring-services/jobs/{id}` on GitHub Pages
- **THEN** the app starts and shows that job's page

### Requirement: API docs link

When the UI calls the scoring service, the footer SHALL show a link to the API's interactive docs, at the API's address followed by `/api/v1/docs`. On mocked API answers it MUST NOT show the link.

#### Scenario: Docs with no API URL

- **WHEN** the UI is built with no API URL and calls the scoring service
- **THEN** the footer links to `/api/v1/docs`

#### Scenario: Docs with an API URL

- **WHEN** the UI is built with the API URL `https://api.example.org`
- **THEN** the footer links to `https://api.example.org/api/v1/docs`

#### Scenario: Mocked answers

- **WHEN** the API is mocked
- **THEN** the footer shows no API docs link

### Requirement: No mock mode in a deployed build

A build with API mocking on MUST NOT also name an API URL, and the deployed site MUST NOT contain the API mocking library or the mock data banner.

#### Scenario: Mocking with an API URL

- **WHEN** a build is made with API mocking on and an API URL set
- **THEN** the build fails

#### Scenario: The deployed build

- **WHEN** `frontend/Dockerfile` builds the site's image
- **THEN** the image build fails if any file in the build contains the API mocking library's worker or the mock data banner's text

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
