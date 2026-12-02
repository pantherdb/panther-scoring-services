# Design

## Context

- **The engine** (#90) exports `score(TreegrafterInput, *, data_dir, timeout) -> TreegrafterResult`, `check_data()`, `annotations()`, `DATA_VERSION` (`"19"`), `TimeLimitError` and `TreegrafterError` from `panther_engine.treegrafter`.
  - `score()` raises `ValueError` for a sequence outside `[A-Z._*]+` or with no letter, `MissingDataError` without the data, `TimeLimitError` past its deadline, and `TreegrafterError` when a tool or EBI's code fails.
  - It runs `hmmsearch --cpu 0` and EPA-ng with one thread, and takes no thread count.
  - Its result is `hit` (15 fields, or `None`) and `annotations`, the date of the PAINT release it read.
- **The API's pattern for a service** is in `api/CLAUDE.md`, "Adding a Service". hmmscore went through it last, in four changes. The decisions this change reuses are in the archived changes `add-hmmscore-job` (input rules, residue limit) and `wire-hmmscore` (decision 2, settings as `JobOptions`; decision 3, the time limit and its 503; the running cap).
- **The frontend** has the HMM scoring form (`features/hmmscore/`), whose sequence box, checks and busy message this form shares. It also has the job page's per-service result (`features/jobs/JobResult.tsx`), "Edit and resubmit" (`keptInput.ts`, `formFields.ts`) and the coming-soon page that `/treegrafter` shows today.
- **The timings** come from #90 (`adopt-treegrafter` tasks.md, Notes):
  - on arm64, 43 to 103 s a protein, with a median of 50 s;
  - `random300` took 146 s and `apoe-stop` 98 s, but #90's Notes call both outliers, timed before an hour's gap in the log when the Mac may have slept, so this design doesn't rely on them;
  - `hmmsearch` takes about 45 s for any query, reading the 3.4 GB library;
  - EPA-ng took up to 48 s and peaked at 2.3 GB, and EBI's in-process steps took up to about 20 s.

  No timing on amd64, the server's architecture, has been taken yet.

## Goals / Non-Goals

**Goals:**

- A `treegrafter` job that returns the engine's result unchanged, so parity stays where #90 proved it.
- The same rules, limits and messages as hmmscore wherever the two services meet: the sequence box, the residue limit, the busy message, the time limit's shape and its `503`.
- Real jobs tested in CI against the engine's committed fixture, with no download.

**Non-Goals:**

- **GO term, protein class and subfamily names** (proposal, Open Questions). This change shows IDs with links.
- **The legacy page's tree viewer** with the grafted sequence highlighted. It depended on the website's session and its tree applet.
- **Placement confidence** (EPA-ng's weight). EBI's output doesn't have it (`adopt-treegrafter`, design.md, Open Questions).
- **Moving the website's grafting to this job.** That's parked (#44).

## Decisions

### 1. One change for the contract, the form and the wiring

hmmscore took three changes because its contract and form came before its port, so the API answered `501` in between. TreeGrafter's engine already exists, so there's no gap to bridge. The contract, the form and the wiring are planned and reviewed together, and the job works the day it ships.

*Alternative:* split the API and the frontend into two changes. Held back: the frontend's types come from the schema the API change commits, so the frontend change would wait on the API one anyway, and two reviews would cover one contract.

### 2. The input: hmmscore's model, with treegrafter's characters

`jobs/treegrafter.py` defines `TreegrafterInput` with the shared `normalise_sequence` and its own `SequenceRules`:

- **The characters:** `[A-Za-z._*]`, with at least one letter. This is the engine's `[A-Z._*]` after upper-casing, so the API never sends a sequence that `score()` refuses with `ValueError`.
- **The messages:**
  - more than one `>`: hmmscore's;
  - no letters: hmmscore's, "The sequence has no residues.";
  - any other character: "The sequence must be one-letter residue codes, the letters A to Z, and may also hold . _ and *. Remove any ~, -, digit, other punctuation or other character." It names `~` and `-` first, since those are what a user moving from HMM scoring will paste (row 15).
- **Residues** are counted as hmmscore's are: every character but a final `*`. That gives one limit with one meaning across both forms.
- **The residue limit** is a setting, `PANTHER_API_TREEGRAFTER_MAX_RESIDUES`, 10,000 by default and at most. The router checks it as it checks hmmscore's (`api/CLAUDE.md`, "A limit that's a setting is checked in the router"). The check is generalised to take the service and its limit, so the two services share one function.

### 3. The result mirrors the engine's, as a model

`TreegrafterHit` and `TreegrafterResult` mirror the engine's dataclasses field for field. `go_terms` is a list where the engine has a tuple, since JSON has no tuple.

- The result is small, about 1 KB, so it stays a model, as hmmscore's and cSNP's do, not a `SerializedResult`.
- The worker's adapter, `run_treegrafter`, converts it as `run_hmmscore` does.
- Every field is kept, the coordinates and domain scores included, even though the page shows only some of them. The API mirrors the engine, and the website may want the rest.

### 4. The time limit: hmmscore's formula, treegrafter's settings

`work.hmmscore_time_limit` becomes `time_limit(residues, floor, ceiling)`, and each service calls it with its own settings. It's still over the fixed 10,000, never the configured residue limit (divergence 14's reasoning, carried into row 17).

| Setting | Default | Why |
| ------- | ------: | --- |
| `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` | 300 | The floor is what any graft costs, whatever its length: about 45 s of `hmmsearch` reading the library, then up to 48 s of EPA-ng and about 20 s of EBI's steps on the worst family, about 115 s in all. hmmscore's 120 s would leave no margin; 300 s gives about two and a half times. It's a starting point: the server's measurement replaces it |
| `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` | 720 | hmmscore's. Titin's first 10,000 residues took 103 s, so length matters less than for hmmscore; the ceiling is there for a slow or busy server |

APOE's 317 residues get 313 s. Both values reach the worker as fields of `JobOptions` (`wire-hmmscore`, decision 2). The API refuses to start when the minimum is over the limit, as it does for hmmscore.

*Alternative:* one flat limit. Held back: hmmscore's shape is already documented and approved (row 14), and a server that measures a slower floor changes one setting.

### 5. A graft past its time limit

The runner catches `panther_engine.treegrafter.TimeLimitError` as it catches hmmscore's. The job fails with a `503` and a detail of the API's own for each service, `runner.TIME_LIMIT_DETAILS[service]`. For treegrafter it says "graft" where hmmscore's says "search". The finish line is the same `WARNING`, naming the residues, the limit and the run time, with no traceback.

*Alternative:* one detail for both. Held back: "The search took longer" is wrong for a graft, whose slow step can be EPA-ng.

### 6. The running cap

`JobRunner`'s `max_running` gains `treegrafter`, from `PANTHER_API_TREEGRAFTER_MAX_RUNNING`, 1 by default. The caps are per service, so a running `hmmscore` job never holds back a `treegrafter` job.

On the default 2 workers, one of each can run at once, each reading a library of 3.4 GB or more, with EPA-ng's 2.3 GB on top. Whether the server needs a shared cap is the proposal's open question. `job_workers` already bounds the total, so no new mechanism is added now.

### 7. Startup check, versions and the annotation release

- `main.DATA_CHECKS` gains `("treegrafter", "treegrafter", panther_engine.treegrafter)`, which logs an error and doesn't stop the API (`api/CLAUDE.md`).
- `versions.read_versions()` gains `DataVersion(service="treegrafter", panther=DATA_VERSION)`, fourth, in the order the services were ported.
- **The annotation release is in each job's result, not in the versions report.** The report is read once at startup, but `treegrafter data fetch` can make a new release active while the API runs. The engine reads the active release once per graft and returns its date, so the job's `annotations` is always the release that made its answer. The report's `{"service": "treegrafter", "panther": "19"}` names the library, which doesn't change while the API runs.

*Alternative:* the active release in the versions report, read at startup with `annotations()`. Held back: it could name the wrong release for the jobs that follow a fetch. Showing the release's GO release beside its date can come later, from `annotations()`, without changing the result.

### 8. The frontend: HMM scoring's form, a result of its own

- **The form:** `features/treegrafter/` copies `features/hmmscore/`'s structure: page, form, `checks.ts` and submit hook.
  - The checks that HMM scoring's `checks.ts` makes are moved into one function that takes the allowed characters and its messages. Each form passes its own, so the two can't drift on normalising, residue counting or the length limits.
  - The example is HMM scoring's APOE, as one shared constant.
- **"Edit and resubmit":** `KEPT_FIELDS` and `formFields.ts` gain `treegrafter: ['sequence']`.
- **The result:** a `TreegrafterHit` component on the job page:
  - a definition list of the PANTHER ID, graft node, graft point, protein class, GO terms, score and E-value, and the annotation release;
  - for a family that can't be placed, the PANTHER ID, score and E-value stay, and one message replaces the node, graft point, protein class and GO terms;
  - for a placed hit with no protein class, graft point or GO terms, that row says so, with no link;
  - for no hit, one message in place of the list.
- **The links** go in one module, `app/links.ts`: pantherdb.org's family page, which moves there from `HmmscoreHit.tsx`, pantherdb.org's category page, and AmiGO's term page. Each opens in a new tab with `rel="noopener noreferrer"`, and its accessible name says so.
- **The service:** the router's `/treegrafter` route shows the form. With no service left to mark, the coming-soon mark goes: `ComingSoonPage`, `ComingSoonBadge`, `services.ts`'s `comingSoon` field and their tests, and the `scoring-ui` requirement with them. The project's scope is these four services (`CLAUDE.md`), so no page would reach them. A later service, with a team decision on scope, can bring a mark back.
- **The mocks:** MSW's job handler gains `treegrafter`, with a made-up hit on `PTHR00000`, as hmmscore's mock does, under the mock data banner.

### 9. Tests and the fixture

- **API unit tests:** for the model, the router's residue check, the settings, the time limit, the cap and the 503, with a stand-in `run_job` (`api/CLAUDE.md`, Tests).
- **Real jobs** (`tests/test_treegrafter_scoring.py`) graft the golden cases `apoe`, `pthr11034` and `random300` through the API, against the engine's committed fixture, which a pytest fixture installs in a temporary data folder. They're marked `tools("hmmsearch", "epa-ng")` only, as the engine's own fixture-based tests are: the `data` marker checks `PANTHER_DATA_DIR`, which a folder installed during the test can't satisfy.
  - **The comparison:** each job's hit is turned back into the engine's `TreegrafterHit`, with `go_terms` as a tuple, and compared with the golden through the engine's `differences()`, which leaves out the graft point, since EBI's row has none. `apoe`'s graft point, `PTN002498710`, is checked on its own. A plain `==` against `expected_hit` would fail on both.
  - **Group 0 asks the engine developer for two things.** First, an `__all__` for `treegrafter.parity`, exporting `Case`, `read_cases`, `sequence_of`, `expected_hit`, `differences` and `data_folder`, as `wire-hmmscore` asked for `hmmscore.parity`'s. Second, a command that installs the committed fixture into a data folder that lasts (decision 10).
- **CI:** `api-image` runs them on amd64 and arm64, with `engine/` mounted as the hmmscore tests have it, so the fixture is there. There's no data step. The fixture's goldens are the same on both architectures (#90).
- **Frontend:** unit tests for the form, its checks, the result and the links, with MSW. The e2e `treegrafter.spec.ts` runs against the mock; an `@api` case runs against a real API, as hmmscore's does.

### 10. The server's data

- **On the server:** the engine developer fetches the library and the current pinned release with `panther-engine treegrafter data fetch`, measures a graft's time and memory there, and sets the time limits and the cap from them, as #68 did for hmmscore.
- **On a developer's machine:** the full library is 8.2 GB unpacked, too much for a form check. So group 0 adds an engine command that installs the committed fixture into `--data-dir`, wrapping `data.install_fixture`, with a name the engine developer chooses. From `engine/`, it writes `treegrafter/19/` into `.data/`, which compose's `api` service already mounts. The `@api` e2e spec, manual QA's real-API case and `docs/testing/api.md` use it. The fixture's three families give the goldens' answers: APOE grafts to `PTHR18976:SF2` at `AN163`. Any protein outside them gets no hit.
- **Not the API image:** it copies only `engine/src/`, so the fixture isn't in it, and the command runs from a checkout.

## Risks / Trade-offs

- **[The server's timings differ from arm64's]** → The defaults are settings, and the server sets them once it's measured, as for hmmscore.
- **[hmmscore and treegrafter at once exhaust the server's memory]** → `job_workers` bounds the total. The server can set either cap, or the worker count, and a shared cap is an open question.
- **[A user pastes a sequence with `~` from HMM scoring]** → The `422`'s message names `~` and `-` first, and the form checks it before sending. Row 15 records why.
- **[pantherdb.org's category page doesn't cover every current protein class]** → The link is the only place the ID is resolved. If it fails, the ID is still shown, and a later change can link elsewhere (proposal, Open Questions).
- **[A developer's `.data/` holds the fixture, not the full library]** → The fixture answers only for its three families. `docs/testing/api.md` says so, and names the full fetch for anything else.

## Migration Plan

Additive. Before this change, a `treegrafter` request is a `422` (an unknown `service`); after it, it's a job. Nothing else changes for the other services, apart from hmmscore's time-limit function taking its settings as arguments.

On the server, the data comes first. An API without it starts, logs the error, and fails `treegrafter` jobs with the generic `500`, so the deploy order doesn't break anything. Rollback is a revert. The data can stay where it is.

## Open Questions

- **The protein class link's target:** pantherdb.org's category page, as the legacy page linked it, needs team verification for current classes. If it's wrong, the target changes, but the spec's requirement doesn't.
- **Whether to show the GO release** beside the annotation date: deferred to the names follow-up, which will read the GO release anyway.
