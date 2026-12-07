# Tasks

Start from `main`, once this change's artifacts are approved. #90 (`adopt-treegrafter`) merged on 2026-12-01, and #93 (`fix-job-page`) on 2026-12-02: the frontend tasks build on its `useOpenStartedJob`, its leaving rule and its `startedJobs` test helper. Group 0 is the engine developer's, and comes before 2.2, 3.6, 4.1 and 4.2, which use what it adds. Rows 15, 16 and 17 must be approved before the change merges (4.4).

## 0. Engine (the engine developer's)

- [x] 0.1 `treegrafter/parity.py` gains an `__all__` with what the API's tests use: `Case`, `read_cases`, `sequence_of`, `expected_hit`, `differences` and `data_folder` (design.md, decision 9). Verify that the engine's checks pass
- [x] 0.2 A treegrafter CLI command, `panther-engine treegrafter data install-fixture`, that installs the committed fixture into `--data-dir`, wrapping `data.install_fixture`, so `treegrafter/19/` holds the fixture's library and its prepared, active release (decision 10). Verify in `engine/tests/test_treegrafter_cli.py`: after the command, `check_data()` passes on the folder, and `score()` grafts APOE to `PTHR18976:SF2` at `AN163`
- [x] 0.3 Engine checks: `uv run ruff check`, `ruff format --check`, `basedpyright` and `pytest` pass, natively and in the engine image

## 1. API: the treegrafter job

- [x] 1.1 `jobs/treegrafter.py`: `TreegrafterInput` with the shared `normalise_sequence` and its own `SequenceRules` (`[A-Za-z._*]`, needs a letter, and the messages of decision 2), `residues` counted as hmmscore's, and `log_summary()`. `TreegrafterHit` and `TreegrafterResult` mirror the engine's dataclasses field for field, with `go_terms` as a list. `run_treegrafter(request, *, timeout)` calls the engine's `score()` and converts its result (decision 3). `TREEGRAFTER_MAX_RESIDUES = 10_000` lives here, as hmmscore's does. Verify in a new `tests/test_treegrafter_input.py`:
  - every scenario of `scoring-input`'s treegrafter requirements;
  - no error body contains a distinctive invalid sequence;
  - `run_treegrafter` maps a placed hit, a family alone and a `null` hit field for field, with the engine's `score` replaced in-process.

  (spec: scoring-input, all three treegrafter requirements)
- [x] 1.2 `jobs/work.py`:
  - `TreegrafterJobRequest` joins `JobRequest`, `TreegrafterResult` joins `JobResult`, and `treegrafter` joins `Service`;
  - `JobOptions` gains `treegrafter_time_limit_seconds` and `treegrafter_min_time_limit_seconds`;
  - `hmmscore_time_limit` becomes `time_limit(residues, floor, ceiling)`, over the fixed 10,000, and hmmscore's case calls it with its settings;
  - `run_job`'s treegrafter case calls `run_treegrafter` with the limit from treegrafter's settings.

  `jobs/models.py` gains `TreegrafterJob`. Verify:
  - `tests/test_jobs.py`'s service list check passes with the new member;
  - `time_limit` gives hmmscore's existing values unchanged (139 s at 317 residues), and treegrafter's defaults give 300 s at 0 residues, 313 s at 317 and 720 s at 10,000;
  - a valid request gets `202` and a job, with the engine's `score` replaced.

  (spec: treegrafter job request; treegrafter job grafts with the engine; treegrafter time limit by length)
- [x] 1.3 `settings.py`:
  - `treegrafter_max_residues` (10,000, at most 10,000);
  - `treegrafter_time_limit_seconds` (720) and `treegrafter_min_time_limit_seconds` (300), refused at startup when the minimum is over the limit, naming both;
  - `treegrafter_max_running` (1, at least 1);
  - `hmm_library_max_running` (1, at least 1), `PANTHER_API_HMM_LIBRARY_MAX_RUNNING`, the cap shared by hmmscore and treegrafter.

  `main.py` passes them into `JobOptions`, `max_running` and `shared_running`. Verify in `tests/test_settings.py`: the defaults, each invalid value, and the minimum over the limit (spec: Configuration from the environment; treegrafter time limit by length)
- [x] 1.4 `routers/jobs.py`: the residue check becomes one function that takes the service, its input's residues and its limit, used for `hmmscore` and `treegrafter`. Verify in `tests/test_jobs.py`: treegrafter's 10,000 passes; 10,001, and 9,998 letters followed by `.*_`, are `422`s naming 10,000 with the `loc` `["body", "treegrafter", "input", "sequence"]`; with the setting at 5,000, the message names 5,000; and hmmscore's residue tests pass unchanged (spec: treegrafter residue limit)
- [x] 1.5 `jobs/runner.py`: `panther_engine.treegrafter.TimeLimitError` fails the job with `503` and `TIME_LIMIT_DETAILS["treegrafter"]`, "The graft took longer than this service allows. The server may be busy: try again later, or with a shorter sequence."; hmmscore's detail is unchanged. The finish line is the same `WARNING`, with residues, limit and run time. `TreegrafterError` and `MissingDataError` fail it with the generic `500`, holding neither message. Verify in `tests/test_jobs.py` and `tests/test_job_logs.py`, through stand-ins in `job_helpers.py`, each beside a success (spec: A treegrafter job past its time limit; A job past its time limit is logged as such; treegrafter job grafts with the engine: A grafting tool fails, The treegrafter data isn't there)
- [x] 1.6 The running caps: `max_running` gains `treegrafter`, and `JobRunner` gains `shared_running`, with `_waiting` counting it (decision 6). Verify on a `JobRunner` of its own, with a stand-in `run_job`:
  - two treegrafter jobs with a cap of one;
  - with a shared cap of 1: a graft waiting behind an hmmscore job, an hmmscore job behind a graft, and a `tools` job running beside them;
  - with a shared cap of 2 on 3 workers: a graft beside a running hmmscore job, and an `hmmscore` job beside a waiting treegrafter job;
  - jobs waiting for the shared cap filling the waiting cap;
  - a failed job freeing its own place and the shared one;
  - `JobRunner` refusing a shared cap that names an unknown service, or is below 1;
  - hmmscore's cap tests passing unchanged.

  (spec: A cap on treegrafter jobs running at once; A cap shared by hmmscore and treegrafter jobs; A cap on hmmscore jobs running at once)
- [x] 1.7 Startup and versions: `main.DATA_CHECKS` gains treegrafter, and `read_versions()` lists `DataVersion(service="treegrafter", panther=DATA_VERSION)` fourth (decision 7). Verify:
  - in `tests/test_limits.py`, other services' data without treegrafter's logs only the treegrafter error, and health is 200; with the treegrafter check patched to pass, there's no treegrafter error;
  - in `tests/test_versions.py`, the report lists all four, in order;
  - in `tests/test_jobs.py`, a `treegrafter` job's `versions.data` is treegrafter's alone.

  (spec: Startup check of the treegrafter data; Versions report; Job shape)
- [x] 1.8 Regenerate `api/openapi.json` with `uv run python -m panther_api.openapi`. Verify that `tests/test_openapi.py` passes, that the schema has the `treegrafter` member and the hit's required fields and types, and, in `git diff --ignore-cr-at-eol api/openapi.json`, that the existing members' definitions are unchanged apart from list separators, such as the comma after `hmmscore`'s entry in each discriminator `mapping` and `oneOf` (spec: treegrafter job shape)

## 2. API: with the tools and the fixture

- [x] 2.1 `tests/markers.py`: `tools("hmmsearch", "epa-ng")` checks EPA-ng at the image's version as it checks HMMER's. No `data` marker: the tests install their own data folder (decision 9). Verify with a test of the marker against a stand-in program reporting another version
- [x] 2.2 A new `tests/test_treegrafter_scoring.py`, marked `tools("hmmsearch", "epa-ng")`, with a pytest fixture that installs the engine's committed fixture in a temporary data folder through `panther_engine.treegrafter.parity.data_folder` (0.1) and points `PANTHER_DATA_DIR` at it. It runs real jobs through the API for `apoe`, `pthr11034` and `random300`. Each job's hit is turned back into the engine's `TreegrafterHit`, with `go_terms` as a tuple, and compared with `expected_hit` through `differences`, which leaves out the graft point; `apoe`'s graft point is checked on its own, as `PTN002498710`. Each job's `annotations` is the fixture's release date, `2026-08-28`. It also calls `run_treegrafter` in-process with a timeout of a millisecond, for the time limit. Verify that they pass in the API image, and skip natively on Windows (spec: treegrafter job grafts with the engine: The TreeGrafter form's example, A family that can't be placed, No treegrafter hit)
- [x] 2.3 CI's `api-image` job, on both architectures: run `tests/test_treegrafter_scoring.py` with `PANTHER_REQUIRE_TOOLS=1`, with `api/` and `engine/` mounted as the hmmscore step mounts them. No data step is needed: the fixture is in the repository. Verify in the pull request's CI logs that they run, not skip, on both legs
- [x] 2.4 API checks: `uv run ruff check`, `ruff format --check`, `basedpyright` and `pytest` pass natively, and the image's tests pass

## 3. Frontend

- [x] 3.1 Regenerate the types (`npm run api:types`). `wire.ts`'s `fromWireJob` gains the `treegrafter` case, and the `Record`s over services gain it. Verify that `npm run api:types:check` and `type-check` pass
- [x] 3.2 The shared sequence checks: HMM scoring's `checks.ts` becomes one function that takes the allowed characters and their messages, and APOE becomes one shared example. HMM scoring passes its own rules. Verify that `tests/features/hmmscore/` passes unchanged
- [x] 3.3 `features/treegrafter/`: the page, the form, its checks with treegrafter's characters, and its submit hook through `useOpenStartedJob`, keyed on `location.key` as the other forms are. The router's `/treegrafter` shows it. The coming-soon mark goes: `ComingSoonPage`, `ComingSoonBadge`, `services.ts`'s `comingSoon` field and their tests (decision 8). `KEPT_FIELDS` and `formFields.ts` gain `treegrafter: ['sequence']`; `JobNextSteps` gains "New TreeGrafter search". Verify in a new `tests/features/treegrafter/TreegrafterPage.test.tsx`, with MSW:
  - every scenario of the TreeGrafter form, its checks, its server field errors, its submit failures and its submit;
  - leaving while the job starts;
  - "Edit and resubmit";
  - the next step.

  Also verify that `tests/layout/AppHeader.test.tsx` and `tests/features/home/HomePage.test.tsx` show no "coming soon" mark, and that the home page links all four forms (spec: TreeGrafter form; TreeGrafter form checks the input before sending; TreeGrafter server field errors shown on the sequence; TreeGrafter submit failures; Submitting a TreeGrafter request opens its job; The next step from a job's page; The home page shows every service; the removed Services marked coming soon)
- [x] 3.4 The result: `features/jobs/TreegrafterHit.tsx` shows a placed hit; one with no protein class, graft point or GO terms, each row saying so with no link; a family alone, keeping its PANTHER ID, score and E-value; and no hit; with the annotation release (decision 8). `app/links.ts` holds the three links, and `HmmscoreHit.tsx` uses it for its family link. Verify:
  - in a new `tests/features/jobs/TreegrafterHit.test.tsx`, each case, and that the links' `href`s, `target`, `rel` and accessible names are right;
  - in `tests/features/jobs/JobPage.test.tsx`, a treegrafter job past its time limit, beside a succeeded one, and that the page shows PANTHER 19 for its data;
  - `HmmscoreHit`'s tests pass unchanged.

  (spec: TreeGrafter results on the job page; TreeGrafter links open in a new tab; A TreeGrafter job past its time limit on the job page)
- [x] 3.5 Mocks: MSW's job handler and `jobs.ts` gain a `treegrafter` job with a made-up hit on `PTHR00000`, and `versions.ts` lists treegrafter's PANTHER 19. Verify that the mock-data e2e spec still shows the banner on a treegrafter job's page
- [x] 3.6 e2e (the untagged and mock specs done; the `@api` case waits for 0.2): a new `e2e/treegrafter.spec.ts`. The untagged spec runs the form against the mock: the example, a `~` refused before sending, and the job page. The `@api` spec grafts the example against a real API whose `.data/` holds the fixture, installed with 0.2's command, and checks `PTHR18976:SF2` and `AN163`, waiting up to 120 s. `e2e/shell.spec.ts` checks that no tab has a "coming soon" mark. Verify with `npm run test:e2e`, in mock mode, and in api mode against an API run with `docker run` on another port, such as 8001
- [x] 3.7 Frontend checks: `format:check`, `lint`, `type-check`, `npm test -- --run` and `npm run test:e2e`, desktop and mobile

## 4. Docs

- [x] 4.1 `docs/testing/api.md`: a treegrafter section with a real job on the fixture, installed into `.data/` with 0.2's command; that the fixture answers only for its three families, and the full fetch for anything else; and the five settings in the settings table. `api/README.md`: treegrafter runs. Verify the commands against `engine/src/panther_engine/treegrafter/cli.py`
- [x] 4.2 `docs/testing/frontend.md`: the treegrafter mocks and specs. A new `docs/manual-qa/05-treegrafter-form.md`, in the folder's format: the form and its example, a `~` refused, the mock job page, and, against the real API with the fixture installed by 0.2's command, the example's `PTHR18976:SF2` at `AN163` with its GO terms linked. Verify with `npx markdownlint-cli2`
- [x] 4.3 `docs/deployment/runbook-server.md`: the treegrafter data under `treegrafter/19/`, fetched with `panther-engine treegrafter data fetch`, and the five settings, with the engine developer setting the server's values once measured. No memory figure for the server
- [x] 4.4 `docs/parity/divergences.md`:
  - row 15, approved in #97: its text names the API's `422`;
  - row 16, `treegrafter`, the residue limit: at most 10,000, where EBI's command line has none. Proposed by this change, for the product owner, as row 11;
  - row 17, `treegrafter`, the time limit by length, 300 to 720 s. Proposed by this change, for the engine developer, as row 14.

  Verify with `npx markdownlint-cli2`. The change doesn't merge until rows 15, 16 and 17 have their approvers
- [x] 4.6 After #95 merges and `main` is merged in: the three `scoring-ui` wording points from #95's review, as MODIFIED requirements, describing what `main` does, with no code change. A job page moving to another job shows the new job or says it's loading, never the previous one, rather than always starting again from loading. "A job the page can't show" says it overrides the next step, the tab mark, and the service and status that the other requirements ask for. Following a form's own tab while a request is pending gives a fresh form whose submit may be used, so each submission is a job of its own, for every form and the tools check. Verify with `npx openspec validate add-treegrafter-job --strict`
- [x] 4.5 `api/CLAUDE.md`: "Adding a Service" says treegrafter went through the pattern in one change, since its engine came first, that the time limit and the own cap are per service, and that hmmscore and treegrafter also share a cap. `frontend/CLAUDE.md`: the shared sequence checks and `app/links.ts`; the line on `services.ts` drops the coming-soon pages and the `comingSoon` flag. Final check, from the root: `npx markdownlint-cli2`, `npx openspec validate --all` and `npx openspec validate add-treegrafter-job --strict`

## Workflow follow-up

- **Review:** the API developer and the frontend developer review the artifacts. The engine developer reviews group 0, decisions 9 and 10 and the data step, and approves rows 15 and 17; the product owner approves row 16.
- **The server:** the engine developer fetches the treegrafter data, measures a graft's time and memory there, and sets the five settings, as #68 did for hmmscore.
- **After the implementation merges,** archive with `/opsx:archive`. Before that, move into `CLAUDE.md` or `docs/` any lesson that applies beyond this change.
- **The names follow-up:** GO term, protein class and subfamily names need an engine change (proposal, Open Questions).

## Notes

### Next action

Every task is done. 4.6 was done on 2026-12-04, after #95 merged and `main` was merged in: `scoring-ui`'s "Job page at its own URL", "A job the page can't show", the tools check and the cSNP, refmap and hmmscore submit requirements are MODIFIED, and TreeGrafter's ADDED one says the same, with no code change. Next: Dustin's review, then merge and `/opsx:archive`. 2.2 to 2.4, the `@api` cases of 3.6, 4.1 and 4.2 were done on 2026-12-04: `api/tests/test_treegrafter_scoring.py` passed in the API image (16 with `test_markers.py`) and skips natively; CI's `api-image` job runs it with `PANTHER_REQUIRE_TOOLS=1`, so a skip there fails, and the pull request's CI log shows both legs. The two `@api` treegrafter specs passed on both projects against the API image run with `docker run` on port 8001, with the fixture installed in `.data/` by `install-fixture`. Earlier: groups 0, 1 and 3, 2.1 and 4.3 to 4.5; the tests of 1.2 and 1.4 to 1.7 are in `api/tests/test_treegrafter_jobs.py`, with the shared runner helpers in `tests/runner_helpers.py` and the `gate` fixture in `conftest.py`.

### Blockers

- None. Rows 16 and 17 were approved on #94 on 2026-12-04, row 16 by the product owner and row 17 by the engine developer, and `divergences.md` names them. Row 15 is approved (#97).

### Failed approaches

None yet.

### Lessons learned

- **3.2 was mostly done already:** `components/sequence.ts` had `checkSequence(text, rules)` and `components/apoe.ts` the shared APOE, so TreeGrafter only added `TREEGRAFTER_SEQUENCE`.
- **The engine doesn't export EPA-ng's version,** so `api/tests/markers.py` pins `EPA_NG_VERSION` and `test_markers.py` checks it against `engine/tools-env/epa-ng-*.lock`. An engine constant would replace both.
- **The full Vitest run on Windows** can time out a few cSNP and refmap tests at 5 s under load; they pass alone, and passed in the next full run.
