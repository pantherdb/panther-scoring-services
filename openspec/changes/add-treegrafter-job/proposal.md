# Proposal

**Area:** cross-cutting: `api/` and `frontend/`, with their docs, tests and CI, and two small tasks in `engine/` for the engine developer (tasks.md, group 0): an `__all__` for `treegrafter.parity`, so the API's tests can install the fixture and compare with the goldens, as `wire-hmmscore` asked for `hmmscore.parity`'s; and a command that installs the committed fixture into a data folder, for compose, the `@api` e2e spec and manual QA. The engine developer also reviews how the API calls `panther_engine.treegrafter`, approves divergence rows 15 and 17, and owns the data step on the server.

**Depends on:**

- **`adopt-treegrafter` (#90), merged on 2026-12-01 (`2ee649a`):** the engine's `score()`, `check_data()`, `annotations()`, `DATA_VERSION`, `TimeLimitError` and `TreegrafterError`, the fixture, the goldens, and divergence row 15, which the engine developer approved when archiving it (#97, 2026-12-02). This change doesn't modify its specs.
- **`fix-job-page` (#93), merged on 2026-12-02 (`d7921a0`):** `useOpenStartedJob`, the rule that following a page's own link counts as leaving, and the `startedJobs` test helper, which the TreeGrafter form and its tests use.

## Why

Since #90, the engine grafts a protein onto PANTHER 19's family trees with EBI's TreeGrafter, and it matches EBI's command line on all 12 golden cases and on a new set of 30 proteins against the full library. But no one can use it yet: the API has no `treegrafter` job, and the TreeGrafter tab still says "coming soon". This change adds the job and the form, so the fourth service works end to end, the way `wire-hmmscore` finished HMM scoring.

The engine already exists, so this one change does what took hmmscore three: the contract (`add-hmmscore-job`), the form (`add-hmmscore-form`) and the wiring (`wire-hmmscore`).

## What Changes

- **A `treegrafter` job:** `POST /api/v1/jobs` with `{"service": "treegrafter", "input": {"sequence": ...}}`. Its worker calls the engine's `score()`. The result mirrors the engine's `TreegrafterResult`, field for field:
  - `hit`: the best family's graft, or `null`. A hit has the PANTHER ID, graft node, graft point, GO terms, protein class, scores and coordinates;
  - `annotations`: the date of the PAINT annotation release the graft read.
- **The input rules:**
  - The sequence is normalised as cSNP's and hmmscore's are.
  - It may hold letters, `.`, `_` and `*`, and at least one letter. `~` and `-` get a `422` that says which characters a sequence may hold (row 15).
  - At most 10,000 residues by default, set by `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` and never more, as hmmscore's limit is (proposed row 16). Anushya asked for this on #90, so the website's one limit covers all three sequence services.
- **The limits:**
  - **A time limit that grows with the sequence's length,** by hmmscore's formula. Treegrafter has its own two settings, 300 s for the shortest sequence and 720 s at 10,000 residues (proposed row 17). A job past its limit fails with a `503` that says the server may be busy.
  - **Caps on running jobs:** `PANTHER_API_TREEGRAFTER_MAX_RUNNING`, 1 by default, as hmmscore has its own; and a cap shared by `hmmscore` and `treegrafter` jobs, `PANTHER_API_LIBRARY_MAX_RUNNING`, 1 by default. Each reads a PANTHER HMM library of 3.4 GB or more, and EPA-ng peaked at 2.3 GB in the spike, so by default one of them runs at a time, and a worker stays free for the other services (mugitty on #94, 2026-12-02).
- **Startup and versions:** the API checks the treegrafter data at startup, as it does for the other three services, and logs an error if it's missing. The versions report lists `{"service": "treegrafter", "panther": "19"}`.
- **The form at `/treegrafter`,** in place of the "coming soon" page. It has the same sequence box and checks as HMM scoring, the treegrafter rules, the same busy message, "Edit and resubmit", and human APOE as the example.
- **The result on the job page:**
  - the PANTHER ID, linked to pantherdb.org;
  - the graft node and graft point;
  - the protein class and GO terms, as IDs, each linked to a page that names it;
  - the score and E-value;
  - the annotation release.

  A family that can't be placed says so. A sequence with no hit says that no PANTHER family matched it.
- **The coming-soon mark goes.** With TreeGrafter's form, no service is left to mark, and the scope is these four. The page, the badge, the flag and their requirement are removed.
- **Docs:**
  - `docs/testing/api.md` gets the treegrafter job and its data;
  - manual QA gets `05-treegrafter-form.md`;
  - divergence rows 16 and 17 are proposed;
  - `api/CLAUDE.md` records treegrafter as the fourth service through the pattern.

## Capabilities

### New Capabilities

None. Every requirement belongs to an existing capability, as hmmscore's do.

### Modified Capabilities

- `scoring-input`: the treegrafter sequence rules and residue limit.
- `scoring-jobs`: the `treegrafter` job request, shape, running cap, the cap shared with hmmscore, scoring, time limit, its 503, and the startup data check. hmmscore's running cap leaves room for the shared one. The log line for a job past its time limit now covers both services.
- `api-service`: the versions report lists treegrafter's data.
- `scoring-ui`:
  - the TreeGrafter form, its checks, errors, busy message and submit;
  - the result on the job page, and its links;
  - a job past its time limit;
  - the next step from a treegrafter job's page;
  - the home page linking all four forms, and the coming-soon requirement removed.

## Parity

The job returns the engine's result unchanged, and the engine matches EBI's command line (#90), so a graft's answer doesn't change. This change refuses or stops some inputs that EBI's code would graft:

- **Row 15 (approved):** `~` and `-` are refused. Proposed by `adopt-treegrafter`, and approved by the engine developer when it was archived (#97, 2026-12-02). The API's `422` comes with this change.
- **Row 16 (proposed here):** at most 10,000 residues. EBI's command line has no limit. This follows hmmscore's row 11, which the product owner approved on 2026-11-12. On #94, mugitty agreed to 10,000 for all three sequence services, as the same decision as row 11 (2026-12-02).
- **Row 17 (proposed here):** a time limit on each graft, by length, from 300 s to 720 s. EBI's command line has none. This follows hmmscore's row 14, which the engine developer approved on 2026-11-18.

## Impact

- **`api/`:**
  - `jobs/treegrafter.py`, new;
  - `jobs/work.py`: the request, the result, `JobOptions`, and a time-limit function shared with hmmscore;
  - `jobs/models.py`, `jobs/runner.py`, `routers/jobs.py`, `settings.py`, `main.py`, `versions.py`;
  - `openapi.json`, and the tests.
- **`frontend/`:**
  - `features/treegrafter/`, new;
  - the job page's treegrafter result;
  - `app/services.ts`, `app/api/wire.ts`, `app/formFields.ts`, `features/jobs/keptInput.ts`;
  - the MSW mocks, the generated `schema.d.ts`, and unit and e2e tests.
- **`engine/`:** `treegrafter/parity.py` gains an `__all__`, and the treegrafter CLI a command that installs the fixture. Nothing else in the engine changes.
- **Docs:** `docs/testing/api.md`, `docs/testing/frontend.md`, `docs/deployment/runbook-server.md`, `docs/manual-qa/`, `docs/parity/divergences.md`, `api/README.md`, `api/CLAUDE.md`, `frontend/CLAUDE.md`.
- **CI:** the `api-image` job runs real treegrafter jobs against the engine's committed fixture, which needs no download.
- **The server:** about 4.4 GB of treegrafter data, plus 320 MB for each prepared release, fetched with `panther-engine treegrafter data fetch`. Its timings and memory there set the time limits and the caps, as #68 did for hmmscore. That's the engine developer's step.
- **The website:** `panther-site-java` can move its grafting to this job in #44, a change of its own. On #94, mugitty noted that it needn't stay parked once this job is deployed: the result has everything the website's grafting reads, and the website names the IDs from its own database.

## Open Questions

- **GO term, protein class and subfamily names.** The legacy page showed the names, which it read from the website's database. Neither the engine nor its data has them: the PAINT file holds only IDs. This change shows each ID, linked to a page that names it. Showing the names needs data the engine doesn't fetch yet, such as the GO release's ontology file and PANTHER's protein class list. That's an engine change for the engine developer to decide on, in a follow-up.
- **Where the links go:** GO IDs to AmiGO, the GO Consortium's browser (`amigo.geneontology.org/amigo/term/<id>`); protein classes to pantherdb.org's category page, as the legacy page linked them (`/panther/category.do?categoryAcc=<id>`). Whether pantherdb.org still serves that page for every current protein class needs team verification.
- **The time limit's defaults:** 300 s and 720 s are starting points from arm64 timings: 43 to 103 s a protein, with `hmmsearch` about 45 s of it. #90's two slower times, 146 s and 98 s, are suspect outliers. The server sets them once it's measured there, as it did for hmmscore (#68).
- **The shared cap's name:** `PANTHER_API_LIBRARY_MAX_RUNNING` is a working name, for the PANTHER HMM library both services read. Whether the server can raise it to 2 is for its measurement.
- **Row approvals:** row 16 (product owner) and row 17 (engine developer). Row 15 is approved (#97).
