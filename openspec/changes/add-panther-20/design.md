# Design

## Context

- **The data folder is already split by release.** Each service reads `<service>/<version>/` under `PANTHER_DATA_DIR` (`engine-core`, "Data folder"; [tech-stack.md, Shared Concerns](../../../docs/design/tech-stack.md#shared-concerns), which says "19 today" for refmap, hmmscore and treegrafter). So `hmmscore/20/` can sit beside `hmmscore/19/` with no mount change.
- **The engine reads one release per service.** `VERSION = "19"` is hard-coded in `refmap/organisms.py`, `hmmscore/data.py` and `treegrafter/data.py`. Each service has one `data.json` pin, and refmap one `organisms.json`. `DATA_VERSION` is exported from each package. treegrafter's PAINT URLs are hard-coded to `paint/19.0/<date>/` (`treegrafter/data.py`, `RELEASE_URL`). Its annotation releases are already under `treegrafter/19/annotations/`.
- **The API reports one release per service.** `versions.read_versions()` builds one `DataVersion(service, panther)` per service from `DATA_VERSION`. `Versions.for_service` gives a job its service's entry. `main.DATA_CHECKS` runs one check per service. The request models have no release field. The refmap organism check (`jobs/refmap.py`, `_check_organism`) and the classification route (`routers/refmap.py`) check against the one `ORGANISM_CODES`.
- **Reporting versions in every response** is API recommendation 3 in [tech-stack.md](../../../docs/design/tech-stack.md#api-api-agree-built-around-jobs). **The site moves to the JSON API** (recommendation 2), so the schema has two consumers, `frontend/` and `panther-site-java`.
- **The website will name its release on every call** (review of #102): `"9"` for cSNP, and `"19"`, or `"20"` from the PANTHER 20 site, for the other three. The live API refuses `panther` on every job (`extra_forbidden` on `["body", "treegrafter", "input", "panther"]`), so the API must accept it before the website can send it. An unknown query parameter is ignored, so `GET /refmap/organisms?panther=19` already answers 200.
- **PANTHER 20 is released on 2026-12-15.** Its files are on `data.pantherdb.org` and accessible before then. The API must serve 20 before the release, so the PANTHER 20 website can be tested against it and go live on the day.
- **What's published** on `data.pantherdb.org`, checked on 2026-12-10:
  - TreeGrafter's `PANTHER20.0_data.tar.gz` (2026-12-03), and no `_trees_hmms_only` variant;
  - `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`, 17 GB (2026-12-09);
  - refmap's 20 in `generic_mapping/archive/2026-12-15/` (2026-12-10), whose README says `v.20.0`. Its `stats` lists 1,457 organisms to 19's 1,533: 1,390 codes are in both, 143 are only in 19 and 67 only in 20. ENDPU is in both. The top level is still 19's;
  - `paint/` has `19.0/` only, and `paint/current/` is 19's 2026-08-28 release.

## Goals / Non-Goals

**Goals:**

- Accept a release on every scoring job before any 20 data exists, so the website can name its release.
- Serve releases 19 and 20 side by side from one API before PANTHER 20's release, with 20 the default from the release.
- Keep the release a property of each service, so a later release can reach one service before the others.
- Prove parity for 20 exactly as for 19, with goldens made by each reference on the 20 data.

**Non-Goals:**

- **csnp's data and engine.** It stays on frozen PANTHER 9 data, with `DATA_VERSION` as it is. Its input accepts `"9"`, its only release, and the API lists it with `default` true.
- **A server setting to choose or hide releases** (decision 2).
- **The website's changes.** Sending its release, and the PANTHER 20 site, are its own work in that repository.
- **Dropping 19.** It stays until the team decides otherwise. Dropping it is a change that removes its pins.
- **Showing names for 20's GO terms, protein classes and subfamilies.** That's still `add-treegrafter-job`'s open question, unchanged by the release.

## Decisions

### 1. The release is a field of the input

`input.panther` is an optional string on the `csnp`, `refmap`, `hmmscore` and `treegrafter` inputs (`scoring-input`, "PANTHER release of a scoring input"). The `tools` job reads no data, so its input doesn't take it.

- **Why the input:** a job is the unit that reads data, and its `versions.data` already names what it read. A field keeps one job endpoint, one job store, one versions report and one address. Most of all, it keeps the cap shared by hmmscore and treegrafter, `PANTHER_API_HMM_LIBRARY_MAX_RUNNING`, covering both releases. Two 3.4 GB-plus library reads at once don't fit the server's memory (`add-treegrafter-job`, design.md, decision 6).
- **Why csnp too:** the website names its release on every call, so one rule covers all four of its calls. cSNP accepts only `"9"` (decision 3).
- **Why a string, `"19"`:** it's the form `DataVersion.panther` and the folder names already use. `"19.0"` and `19` are refused rather than coerced, so there's one spelling.
- **Why `panther`:** it's the key the versions report and every job's `versions.data` already return, such as `{"service": "refmap", "panther": "19"}`, so a request and its job's entry use one name. Also considered:
  - `version`, as in pango's `?version=` (pango's site uses `?apiVersion=`); pango's values are dataset labels such as `pango-2`;
  - `panther_version`.

  Either would rename the report's live field.
- **Rejected: a second deployment per release** (`/api/panther20/`, as the legacy site had `/treegrafting19/`). Two containers would each have their own shared cap, workers and job store, and the frontend would need two base URLs.
- **Rejected: the release in the path** (`/api/v20/...`). `/api/v1` is the API contract's version (`api-service`, "Versioned base path"). Mixing the two would make a data release look like a breaking API change.
- **Rejected: a request header,** as pango's `X-API-Version`.
  - **Caching:** jobs aren't cached by URL, and a job's id already fixes its release. On the refmap routes, a query parameter becomes part of the cache key with no extra work. A header needs `Vary`, and RTK Query keys its cache on arguments, not headers.
  - **Routing:** one container serves both releases, so the shared HMM-library cap covers both. A container per release would also need every poll to repeat the header.
  - **Central checks:** the allowed releases depend on the service named in the body. The model's `Literal` already checks the release, fills in the default and refuses anything else, and the schema shows all three. Middleware would show none of it.
  - **Payload:** the release changes what a job computes, so it stays in the input. "Edit and resubmit" and the job log keep it, and the same body always gives the same answer.

### 2. The releases and the default live in the engine, not in a setting

Each of the three service packages exports `RELEASES` (ascending: `("19",)` from step 1, `("19", "20")` once 20 is served in step 3) and `DEFAULT_RELEASE` (`"19"` until PANTHER 20's release, then `"20"`), in place of `DATA_VERSION`. The API builds each input's `panther` as a `Literal` of that service's `RELEASES`, defaulting to `DEFAULT_RELEASE`, so the committed schema states both (`api/CLAUDE.md`, "A limit that's a setting is checked in the router": the schema can't hold a value read at startup).

- **No setting turns a release on or off.** The API serves every release in `RELEASES`. Whether a release's data is installed is a startup log line and a per-job `500`, as missing data is today (`scoring-jobs`, "Startup check of each PANTHER release").
- **Pinned isn't served (decided on #102, 2026-12-11).** Each service also exports `PINNED`, the releases whose `pins/<release>.json` is committed, read from its `pins/` folder. Every engine entry point and command takes any pinned release: scoring, mapping, the data checks, and the data, sample, fixture and parity commands. `RELEASES` is only what the API offers: its `Literal`, the refmap routes' check, the versions report and the startup check. Every release in `RELEASES` is pinned, and the engine's tests check that. So a release's pins, sample, fixture and goldens merge to `main` as they're ready, and the API doesn't offer it until it joins `RELEASES`, a one-line change in the pull request that's deployed with its data (decision 9).
  - **Scoring takes a pinned release too.** The review proposed keeping scoring on `RELEASES`. But the parity commands score through it, and the API alone limits callers to `RELEASES`, so the engine needs no second check.
  - **Rejected: a branch that adds a release to `RELEASES` early and isn't merged until it's deployed.** Nothing enforces that rule, and it means deploying an image that didn't go through `main`.
- **Rejected: `PANTHER_API_<SERVICE>_RELEASES` and a default setting.** The schema's enum and default would then disagree with the server. And a server with 20 switched off would refuse every request that names no release, once the default is 20.
- **Flipping a default, or dropping a release,** is a pull request that changes the engine's constants and pins. The schema, the frontend's types and the CI goldens move with it. Step 4 is such a pull request (decision 9).

### 3. The engine: one pin file per release, the release passed through

- **Pins:** each service's `data.json` splits into one file per release, such as `hmmscore/pins/19.json` and `hmmscore/pins/20.json`. refmap's organism list and hmmscore's sample manifest split the same way, such as `refmap/pins/19-organisms.json` and `hmmscore/pins/19-sample.json`. The exact names are the engine developer's choice. A directory, not keys in one JSON file, so a release's pin is added or removed as whole files, and `git log` of one release's pin reads alone. CI's caches are keyed per file (decision 10).
- **The input dataclasses gain `panther`,** defaulting to `DEFAULT_RELEASE`: `RefmapInput`, `HmmscoreInput` and `TreegrafterInput`. The API's models mirror them field for field (`api/CLAUDE.md`, "The API's models mirror the engine's frozen dataclasses"). `score()` and `map_ids()` read `service_folder(SERVICE, request.panther, data_dir)`. An unpinned release raises `ValueError` before anything runs; the API never sends one.
- **The other entry points take `panther=` as a keyword,** defaulting to `DEFAULT_RELEASE`:
  - `check_data`;
  - refmap's `classification_mappings`, `classification_json_file` and `check_classification_json`;
  - treegrafter's `annotations`.
- **refmap's organisms per release:** `ORGANISM_CODES`, `ORGANISM_NAMES` and `ORGANISM_GENES` become mappings keyed by release, or functions of it. Each is read from that release's committed list at import, still without the data folder.
- **Every data and sample command takes `--panther`,** defaulting to `DEFAULT_RELEASE`. So the runbook's commands gain `--panther 19` wherever they mean 19. Scoring, mapping and parity commands take it too. The commands that pin a release, each service's `data manifest` and hmmscore's `sample build`, take one that isn't pinned yet, checking only that it names one, such as `20`. Every other command takes any pinned release, served or not (decision 2).
- **treegrafter's PAINT pins move into each PANTHER release's file.** `RELEASE_URL` becomes `paint/{release}.0/{date}/...`. `current` resolves only among that release's pins, so once `paint/current/` holds 20's file, `fetch --panther 19` without `--annotations` fails as "moved on". Fetching 19 then needs `--annotations 2026-08-28`, and the runbook says so.
- **csnp keeps `DATA_VERSION`.** The API lists it as `[{"service": "csnp", "panther": "9", "default": true}]`.
- **csnp's field is the API's alone.** The API builds csnp's `panther` as a `Literal` of `(DATA_VERSION,)`, defaulting to it, and `run_csnp()` doesn't pass it on. The engine reads only release 9, so `CsnpInput` gains no field, and the csnp engine and its specs are unchanged. This is the one exception to the API's models mirroring the engine's dataclasses, and `api/CLAUDE.md` says so. If csnp ever gains a second release, it takes the three services' pattern.

### 4. The versions report: one entry per release, with `default`

`DataVersion` gains `default: bool`. The report lists every service's releases in ascending order, after the services' port order (`api-service`, "Versions report"). A job's `versions.data` is the one entry it read: `Versions.for_service(service)` becomes `for_job(service, panther)`.

- **Why `default` on each entry:** the frontend needs one list to build each form's choice and the footer. A job's entry then also says whether it read the default, which helps when reading results across the default's flip.
- **Rejected: a `releases: ["19", "20"]` list per service, with a `default` field.** That's two shapes, one for the report and one for a job. The current flat list stays flat, and only gains a field.
- **The change is additive** in JSON. The generated `schema.d.ts` gains a required `default`, and the frontend and its mocks update in the same pull request.

### 5. The API's checks

- **The release, then the organism.** The refmap organism check moves from the field's `AfterValidator` to a model validator, run after `panther` is valid, against `organisms(panther)`. A shape check stays on the field, so a bad shape is still refused before any list lookup. With an invalid `panther`, the input gets one error, on `panther` (`scoring-input`, "refmap organism is an organism code"). The message names the release, as in "…an organism refmap maps for in PANTHER 20, such as ENDPU". It never echoes the value.
- **The refmap routes take `?panther=`** as an optional string, checked by hand against `panther_engine.refmap.RELEASES`, before the organism code and before any path is built. A value not in it is a `404` problem naming the releases, never echoing the value. FastAPI's own `Literal` validation would add a `422`, which the classification route's schema deliberately lacks. A release that doesn't exist is a missing resource, as an organism refmap doesn't map for is.
- **Startup:** `main.DATA_CHECKS` loops over each service's `RELEASES` and logs one line per missing release, such as "hmmscore jobs for PANTHER 19 will fail until the hmmscore data is in place: …". The classification JSON check runs per refmap release whose data is in place.
- **The log summary names the release,** as in `PANTHER 20, 317 residues` and `ENDPU, PANTHER 19, 6 IDs`. It's a value the API has validated against a fixed list, so it may be logged (`api/CLAUDE.md`, "Never log a submitted value": short validated codes are allowed). It lets the deployment record compare 19's and 20's timings.
- **The worker gets the release in the request,** not in `JobOptions`: it's request data, not a setting.

### 6. The frontend

- **The choice:** each of the three forms reads the versions report it already loads (`features/versions/versionsApi.ts`) and, when the service lists more than one release, shows them, newest first, starting on the entry marked `default`. With one release there's nothing to choose, so no choice is shown. A Mantine `SegmentedControl` labelled "PANTHER release" suits two or three options; that's the frontend developer's call within `frontend/CLAUDE.md`.
- **The request always names the release the form uses,** the default included, and the service's only release when there's no choice. A form loaded before a default flips still gets the release the user saw. When the report hasn't loaded, or failed, the form shows no choice and omits `panther`, so the job reads the default and the form still works (`scoring-ui`, "PANTHER release on the refmap, HMM scoring and TreeGrafter forms").
- **refmap's organisms:** the RTK Query endpoint for `/refmap/organisms` takes the release as its argument, so each release's list is fetched once and cached. Changing the release keeps an organism the new list has, and clears one it lacks, with a note.
- **"Edit and resubmit":** `KEPT_FIELDS` and `formFields.ts` gain `panther` for the three services. Inputs kept before this change lack it, so their jobs offer no "Edit and resubmit", by the existing rule.
- **The job page** shows "PANTHER 19" beside a refmap, hmmscore or treegrafter result, from `versions.data[0]`. **The footer** groups each service's releases and marks the default.
- **The mocks** list both releases for the three services, and a mocked job echoes its request's release in `versions.data`.
- **The cSNP form is unchanged.** It has one release, which a job reads without the field.
- **When it ships:** step 1 only regenerates the types and adds `default` to the mocks, since each service lists one release. The choice and the rest ship in step 3, with 20, so our site offers 20 before PANTHER 20's release, with 19 still the default (decided on #102).

### 7. Parity for 20: the same references, 20's data

- **refmap:** the reference image runs `map_panther.pl` on 20's files, for the test lists and the made-up cases. If 20's release has its own `test_geneList`, it becomes 20's data-test case. `parity full --panther 20` runs every ID.
- **hmmscore:** a 20 data sample is built from 20's library, with the same family selection rule as 19's, as far as 20 has those families. The reference image (HMMER 3.1b2) makes 20's goldens on it, and each architecture gets its own committed `hmmscan` table, as 19's sample has.
- **treegrafter:** a 20 fixture is cut from 20's library and 20's PAINT release for PTHR18976, PTHR11442 and PTHR11034, or replacements where 20 lacks one. EBI's command line at the pinned commit makes 20's goldens on it. `parity check --panther 20` runs the golden set on the full 20 library on the server.
- **Where 20's goldens go:** beside 19's, in a `20/` folder of each service's golden directory. 19's stay where they are, so this change doesn't churn their paths or their READMEs' provenance.
- **No divergence row is expected** (proposal, Parity). A 20 golden the engine can't match is a finding for the engine developer, and that service's 20 doesn't ship until it has an approved row.
- **If a sample or goldens are late (decided on #102, 2026-12-11):** if refmap's or hmmscore's 20 sample or goldens aren't ready by 2026-12-13, that service's 20 is served on a full-library parity run alone, with no differences, recorded in `docs/parity/`. For refmap that's `parity full --panther 20`; for hmmscore, 20's golden set run by the reference and the engine on the full 20 library, as 19's staging run was. Its sample, goldens and CI follow, and its default doesn't flip (task 7.1) until they're in. refmap's goldens are done (task 4.1), and hmmscore's sample and goldens wait only on publishing the sample (task 4.2).

### 8. Publishing the 20 data

The pins need stable URLs and bytes that never change:

- **hmmscore:** `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`, beside `19.0/`, which stays.
- **refmap:** a dated folder, `generic_mapping/archive/2026-12-15/`, with `panther_classifications.tar.gz` and `stats`, published there before the release. On the release day the top level is linked to it. 19's pin points at `archive/2024-06-20/`, which holds the same files as today's top level, so that folder must stay. The top level moves with every release, so neither release is pinned there.
- **treegrafter's library:** `downloads/TreeGrafter/PANTHER20.0_data.tar.gz`, as published. The pin command's survey of it decides whether fetch's skip list needs its annotation file added. The data layout keeps only the library's files (`treegrafter-data`, "Data layout").
- **treegrafter's PAINT release:** generated outside this repository, then published once at `paint/20.0/<date>/` with its `README`, whose second line is `GO release date: YYYY-MM-DD`. Before publishing, run `treegrafter data manifest --release <date> --panther 20` against the full 20 library: it prepares the file and refuses it if any tree node lacks an entry. A file fixed after it's pinned needs a new pin, and so a new date.

### 9. Deployment: four steps, 20 before PANTHER 20's release

The order follows the review of #102: accept the field first, then add 20.

- **Step 1: accept the field.**
  - **What ships:** the engine's release dimension, and the API's field, report, routes and checks.
  - **The releases:** `RELEASES` `("19",)` and `DEFAULT_RELEASE` `"19"` for the three services, and `"9"` for csnp.
  - **No data moves.** A caller that names no release, or names today's, gets the same answer as before.
  - **Deploy** as any image update, and write the dated deployment record.
- **Step 2: the website sends its release.** This is `panther-site-java`'s work, once step 1 is live. From then on, the API **must not roll back to an image from before step 1**: that image refuses `panther`, so every website call would get a `422`.
- **Step 3: add 20, before PANTHER 20's release on 2026-12-15.** Each service's `RELEASES` gains `"20"` once its 20 is pinned and proven, in the API's pull request that's deployed with 20's data (decision 2), and the default stays 19. The order:
  1. With the new image, while the old container keeps serving, fetch and verify 20 for each service into the server's data folder: `panther-engine <service> data fetch --panther 20` and `verify --panther 20`.
  2. Build refmap 20's classification JSON with `build-json --panther 20`.
  3. Check disk space before the hmmscore fetch: it needs about 67 GB, plus room to write while it unpacks.

  The old image never reads `*/20/`, so this is safe while it serves. Then switch the container, check the startup log for no missing release, run each service's example for each release, and write the dated deployment record with 20's timings beside 19's. The PANTHER 20 website tests against it.

  refmap and hmmscore get 20 before the release. treegrafter's PAINT file is generated, but may not be vetted by then, so treegrafter's 20 may follow the release. It's added once the file is vetted, published and pinned (decision 8). Its pins, fixture and goldens merge to `main` as they're ready, since the engine's commands take a pinned release that isn't served. Adding `"20"` to its `RELEASES`, with its default, is the change task 7.5 deploys. Until then treegrafter serves only 19, and nothing changes for its callers.
- **Step 4: the default flips to 20, at PANTHER 20's release.**
  - `DEFAULT_RELEASE` becomes `"20"` for refmap and hmmscore on the release day.
  - treegrafter's becomes `"20"` in the pull request that adds its 20. The release is out by then, so treegrafter's steps 3 and 4 are one deploy.
  - The website isn't affected, since it names its release. Our forms start on 20, and callers that name no release get 20.
  - Until treegrafter serves 20, a call naming `"20"` for it gets a `422` naming 19. The PANTHER 20 website holds grafting back until then (decided on #102).
  - The deployment record states the date of each service's flip.
- **Rollback:**
  - From step 4, roll back to step 3's image, whose default is 19.
  - From step 3, roll back to step 1's image, which reads only `*/19/` and refuses `"20"`.
  - Never roll back past step 1 once the website sends `panther`.
  - The frontend works with any of these API images, since step 1's API already reports `default` and takes `?panther=`.
- **Later releases are separable.** A 21 for one service is that service's pin, its `RELEASES` and maybe its `DEFAULT_RELEASE`. The others don't change.

### 10. Tests and CI

- **API tests that use 19's data name release 19, from step 1.** That covers `refmap_golden.py`'s made-up folder and the hmmscore and treegrafter real jobs on 19's sample and fixture. Without it they'd read the default, 20, after step 4, and step 4 would have to change them.
- **The engine's tests loop over `PINNED`** wherever they check each release's pins, goldens, samples or fixtures, so a release's are checked as soon as they're committed, before it's served. They also check that every release in `RELEASES` is pinned, and that every pinned release is taken whether or not it's served.
- **The engine's tests read 19's data through the default-release aliases,** such as `MANIFEST` and `FOLDER`, until each default flips: 7.1 and 7.5 make them, and `conftest.py`, name 19.
- **New API tests:**
  - the field: accepted values, the default, rejected values without echo, and the schema's values and default: a `const` while a service has one release, an `enum` once it has two;
  - cSNP's field: `"9"` and no field give the same job, another release is refused, and `tools` still refuses the field;
  - the refmap routes' `?panther=`, with its `404`;
  - the report's shape, a job's entry, and the startup lines per release;
  - each beside a success test.
- **Real jobs for 20** run against 20's sample, fixture and refmap data, as 19's do.
- **CI:**
  - refmap's data for both releases;
  - hmmscore's samples for both releases, natively and in the engine image on both architectures;
  - treegrafter's fixtures, which are committed, so they need no download.

  Each download cache is keyed on that release's own pin file.
- **Contract:** regenerate `api/openapi.json`, then `npm run api:types` for `schema.d.ts`.

## Risks / Trade-offs

- **[Clients that name no release switch to 20 at step 4]** → Step 4 is at PANTHER 20's release, so the API's default moves with the site. The website names its release anyway. The proposal marks the change, and the deployment record states the date.
- **[A 20 result links to pantherdb.org family pages that are still 19's]** → Before the release, only a request that names 20 gets one: the PANTHER 20 website's tests, or a user of our site who chooses 20. The job page names the release beside the result, so a mismatch is visible.
- **[Six days from this plan to the release]** → Step 1 needs no 20 data, so it goes first. In step 3, each service can get 20 as soon as its own data is pinned and proven. Step 4 can slip past 2026-12-15 without affecting the website, which names its release; only callers that name no release wait longer for 20. What can't slip is refmap's and hmmscore's 20 being served for the PANTHER 20 website on the day. If a sample or goldens are late, a full-library parity run serves 20 meanwhile (decision 7).
- **[treegrafter's 20 follows the release]** → Its PAINT file may not be vetted by 2026-12-15, and a graft is only as good as the annotations it inherits, so it waits. The PANTHER 20 website's sequence search calls hmmscore and treegrafter, so it could show a family from 20 beside a graft into 19's tree, whose nodes link to pantherdb.org pages that are 20's after the release. Its developer holds grafting back on the PANTHER 20 site until treegrafter serves 20 (decided on #102). On our site, the job page names each result's release.
- **[A release is offered before its data is on the server]** → Pinned isn't served (decision 2). A release joins `RELEASES` only in the pull request that's deployed with its data, after step 3's fetch and verify. The startup check logs a served release whose data is missing.
- **[Rolling back past step 1 breaks the website]** → Once the website sends `panther`, an image from before step 1 refuses it. The runbook says so, and step 1's deployment record names the oldest image that's safe to roll back to.
- **[Two releases' HMM libraries compete for the page cache]** → Each `binHmm` is about 4.9 GiB, and the server's cache is about 6 GB. The shared cap still runs one HMM-library job at a time, so at most one release's library is read at once. A cold read cost about 2.5 s in the [2026-11-20 record](../../../docs/deployment/2026-11-20-server.md), small beside a search. The deployment record measures it for 20.
- **[20's TreeGrafter tarball doesn't match the layout 19's pin expects]** → Survey it first (task 4.3). Fetch's skip list may gain its annotation file. The data layout is unchanged.
- **[20's PAINT file lacks an entry for some tree node]** → `prepare` refuses it before it's active. Check before publishing (decision 8), since a fixed file needs a new pin.
- **[A refmap organism exists in 19 but not 20]** → 143 of 19's organism codes aren't in 20's `stats` (Context). Jobs and the classification route answer by release, and the form clears and says so. The form's ENDPU example is rechecked once 20 is pinned (proposal, Open Questions).
- **[More disk on the server]** → About 72 GB for 20. Checked before the fetch, and recorded.
- **[The change is large and spans all three areas]** → It ships in four steps, each in one or more pull requests of its own (decision 9). Step 1 needs no 20 data. Step 4 is a constant and the regenerated contract.

## Migration Plan

1. Archive `add-treegrafter-job` (#99), so its requirements are in `openspec/specs/`.
2. **Step 1:**
   - the engine's release dimension, with `RELEASES` `("19",)` and `DEFAULT_RELEASE` `"19"`;
   - the API's field on all four jobs, the report's `default`, the refmap routes and the per-release checks;
   - the frontend's regenerated types.

   Deploy it. Nothing changes for current callers.
3. **Step 2:** the website sends its release on every call, in its own repository.
4. **Step 3:** before PANTHER 20's release, for refmap and hmmscore, and for treegrafter once its PAINT file is vetted:
   - publish and pin 20 per service, with its goldens, sample and fixture, merged to `main` as they're ready, since a pinned release isn't served;
   - each service's `RELEASES` gaining `"20"`, the API's 20 jobs, and the frontend's release choice;
   - fetch and verify 20 on the server with the new image, then switch the container.
5. **Step 4:** at the release, flip refmap's and hmmscore's `DEFAULT_RELEASE` to `"20"`, regenerate the contract, and deploy. treegrafter's 20 and its flip follow in one deploy once its PAINT file is vetted.
6. **Rollback:** decision 9. Never past step 1 once the website sends `panther`.

## Open Questions

- **The final names of the pin files** (decision 3) are the engine developer's. They change no behaviour.
- **Whether the release choice is a `SegmentedControl` or a `Select`** is the frontend developer's call.
