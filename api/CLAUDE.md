# api/

The FastAPI app, `panther_api`, for the four scoring services. [README.md](README.md) is the overview: what it serves, and its layout. [docs/testing/api.md](../docs/testing/api.md) has every command and how the tests are set up. This file holds the rules and the traps; the project-wide rules in [../CLAUDE.md](../CLAUDE.md) still apply.

## Before Claiming Anything Works

From `api/`:

```bash
uv run ruff check && uv run ruff format --check && uv run basedpyright && uv run pytest
uv run python -m panther_api.openapi    # after any change to a route, a model or an error
```

If the schema changed, also run `npm run api:types` in `frontend/` and commit `src/app/api/schema.d.ts`. CI's `frontend` job fails when it doesn't match `api/openapi.json`.

If a job's or a report's JSON changed shape, also check the `api-image` job's smoke steps in `.github/workflows/ci.yml`, such as "A csnp job scores a sample protein": they compare the JSON with `jq`, and run only in CI.

## The Contract

- **The OpenAPI schema is the contract** with the frontend and the PANTHER website. Commit `openapi.json` in the same pull request as the change that alters it; `tests/test_openapi.py` fails when they differ.
  - On Windows, the export writes CRLF line endings. If `git diff --ignore-cr-at-eol` shows nothing, restore the file with `git checkout`.
  - The schema should carry the rules the API enforces, such as a `pattern`, so clients learn them before a `422`. Put a rule a custom validator enforces into the schema with `Field(json_schema_extra=...)`.
- **The behaviour is specified in `openspec/specs/`:**
  - `api-service`: what every endpoint shares;
  - `scoring-jobs`: jobs;
  - `scoring-input`: each service's input rules.

  A change in behaviour starts as an OpenSpec change, and its tests follow the spec's scenarios.
- **Every error is RFC 9457 problem details** (`problems.py`). The details:
  - A `422` lists each failing field by its `loc`, with a message written for a person; `problems.py` drops Pydantic's "Value error, " prefix.
  - **A `422` lists at most the first 100 field errors** (`MOST_FIELD_ERRORS`), with the total in `detail`, so a list such as `refmap`'s 100,000 IDs can't produce a body of megabytes.
  - **Never echo a submitted value in an error.** Some Pydantic messages quote the input; `problems.py` rewrites the ones found so far. Test every new request model with a distinctive invalid value, and assert it isn't in the body.
- **Never log a submitted value** either: a sequence, a substitution or an ID. Log its size, as `log_summary()` does, and short codes the API has validated, such as a species.
- **Everything is a job.** `POST /api/v1/jobs` starts one, and `GET /api/v1/jobs/{id}` polls it. Don't add a synchronous scoring endpoint without a team decision; whether `refmap` gets one is an open question in `add-refmap-job`.

## Jobs

- **The work runs in `spawn` worker processes** (`jobs/runner.py`):
  - A worker imports `jobs/work.py` afresh, and gets everything from `run_job`'s arguments: the request, and the `JobOptions` the lifespan built from the settings (`main.job_options`). A worker never reads the settings; a setting the work needs, such as hmmscore's `--cpu` or time limit, becomes a field of `JobOptions`, and `JobRunner` submits the options with every job (`wire-hmmscore`, decision 2).
  - Keep that module, and everything it imports, free of import-time state, and keep its imports light: no FastAPI.
- **Only the event loop touches a job.** The handlers are `async def` and never run work themselves.
- **Validate and normalise in the request model,** before a job starts. Follow the legacy website's clean-up, as `scoring-input` records it, so the engine gets what the legacy scripts got.
- **Check a code against the engine's list, not only its shape,** before a request can reach the engine. cSNP's `species` is checked against `panther_engine.csnp.SPECIES_CODES`. This is how the API avoids the legacy command injection (`CGI-5`).
- **Shapes that more than one service checks** live in `jobs/fields.py`, such as `SPECIES_CODE` and `PRINTABLE`. Each service keeps its own messages. Put a shape into the schema with `schema_pattern()`.
- **How a job fails:**
  - When the engine raises `panther_engine.core.errors.InputError`, the input as a whole can't be processed. The job fails with a `422`, and the engine's message as `detail`; the engine writes that message for the user.
  - When the engine raises `panther_engine.hmmscore.TimeLimitError` or `panther_engine.treegrafter.TimeLimitError`, the search or graft ran past its time limit. That's not the input's fault, since a short query gets there only on a busy server, so the job fails with a `503` and the API's own `detail`, one per service (`runner.TIME_LIMIT_DETAILS`), and the finish line is a `WARNING` naming the limit, without a traceback (`wire-hmmscore`, decision 3). The two `TimeLimitError`s are separate classes: a service with a time limit adds its own to `runner.TIME_LIMIT_ERRORS`.
  - Any other exception fails the job with the generic `500` detail, and its details go only to the log.
  - A problem with one item, such as one substitution that can't be mapped, isn't an error: it belongs in the result.
- **Jobs are kept in memory** until they expire (`PANTHER_API_JOB_EXPIRY_SECONDS`), so a restart loses them. Mind the size of what a job keeps: a result of 100,000 items is tens of megabytes as models.
  - **A large result is kept as JSON** (`wire-refmap`): `run_job` returns `refmap`'s result as a `SerializedResult`, its bytes made in the worker from the engine's own result, with no models built (`run_refmap`), and `get_job` puts those bytes in the job's JSON as they are (`_job_json`), with `Job` still the documented response. A new service with large results does the same; small ones, `csnp`'s and `tools`', stay models.
  - **A job doesn't keep its request:** the runner holds it until the job finishes, and the record keeps only its service and `log_summary()`.
  - **The results budget:** the finished jobs' results share `PANTHER_API_RESULTS_BUDGET_MIB`, each counted by its JSON size when it finishes (`JobStore.succeed`). Over it, the largest results expire first, the oldest first among equal sizes, so one client's burst of large jobs can't expire everyone else's (a failed job frees nothing, so it stays until its time); the finishing one is always kept. A job finishes only through the store: `JobRecord` has no `succeed` or `fail` of its own, so no result escapes the count.
- **A long list is checked in one pass** (#41): `refmap`'s `ids` have a wrap validator that checks every item with one pattern, and raises Pydantic's own errors for the first `MOST_FIELD_ERRORS` bad ones, however many there are, and, when there are more, the last one's `input` an `Unlisted` count of the rest, which `problems.py` adds to the total. A rule added to `ProteinId` must be added to `VALID_ID` too; `test_refmap_input.py` compares the two.
- **The limits** (`harden-api-for-hosting`):
  - `limits.BodyLimit` refuses a body over `PANTHER_API_MAX_BODY_BYTES` with a `413`, before FastAPI reads it. A new service's largest valid request must fit under it; `refmap`'s, about 13 MB, sets the 16 MiB default.
  - `JobRunner.submit()` raises `QueueFullError`, and stores nothing, when `PANTHER_API_MAX_QUEUED_JOBS` jobs already wait; the router answers `503` with `Retry-After`. It counts from the unfinished jobs by service, not jobs whose status is `queued`, which lags a loop turn behind: a job waiting for its service's running cap counts as waiting (`JobRunner._waiting`).
- **CORS** (`deploy-frontend-to-pages`): `cors.Cors` wraps Starlette's `CORSMiddleware` for the origins in `PANTHER_API_CORS_ORIGINS`, and adds nothing when it's empty. It's added after `BodyLimit`, so it runs outside it: a preflight is answered before the limit, and a `413` still carries the CORS headers. Keep that order. A new response header a browser must read goes in `cors.EXPOSED_HEADERS`.
- **Each job names the release it read** (`add-panther-20`): every scoring input takes `panther` (`jobs/release.py`), checked against the engine's `RELEASES` when the input is checked, and stated in the schema when the app is built. `versions.read_versions()` lists every release of every ported service as a `DataVersion` with `default` (`versions.service_releases`), and the store gives each job `Versions.for_job(service, panther)`, so a job names only the release it read, and a `tools` job none. A ported service adds its entry to `service_releases`.
- **The releases and the default are the engine's, never a setting:** `RELEASES` and `DEFAULT_RELEASE` from refmap, hmmscore and treegrafter. Read them when called, not at import, so a test can patch in made-up ones. A request that names no release reads the default, so a change of the default is a behaviour change for those callers. Tests that read a release's data name it, as `"panther": "19"`, so a change of the default changes no test but the defaults'.
- **csnp's `panther` is the API's alone:** it takes only `DATA_VERSION`, `"9"`, and `run_csnp()` doesn't pass it on, since the engine reads only release 9. It's the one exception to the models mirroring the engine's.
- **The startup checks each release of each service's data** with its engine module's `check_data(panther=...)` (`main.DATA_CHECKS`: `csnp`, whose one release is checked without naming it, then each release of `refmap`, `hmmscore` and `treegrafter`), and only logs an error for each one that's missing, naming the release. The checks are independent. Don't make one stop the API: natively, developers run without the data.
- **The log** (`add-api-logging`):
  - `logs.configure_logging()` runs first in the lifespan. It puts one handler on the root logger and routes Uvicorn's loggers through it, so log with `logging.getLogger(__name__)` and nothing else; don't add handlers.
  - `JobRunner` writes each job's one line when it finishes, and a `DEBUG` line when it's submitted. Each service's input model has a `log_summary()` giving its size, such as `HUMAN, 347 residues, 3 substitutions`; basedpyright fails if a new service's input lacks it.
  - An unexpected error's traceback is logged once in ten minutes, keyed by its type and where it was raised, not its message (`_RecentErrors`); the times are the jobs' own, so a test moves them with `store.utcnow`.
  - A job that fails on its input is logged with a fixed outcome, not the engine's message, which is written for the user and could quote the input.
  - A refused submission is logged at most once a minute (`_Refusals`); the next line counts the rest.
  - Log after the work a line describes, never between storing a job and starting its task, or a failure while logging can strand the job. Guard a `DEBUG` line's arguments with `logger.isEnabledFor`.

## The Engine

- **The engine is a library.** Import it; never call it over HTTP. Import only what a module exports in `__all__`, such as `panther_engine.csnp`'s `score`, `CsnpInput`, `SPECIES_CODES` and `DATA_VERSION`.
- **`engine/` belongs to the engine developer.** When the API needs something the engine doesn't export, ask in the pull request or in an OpenSpec change, as `DATA_VERSION` was asked for on #26.
- **The API's models mirror the engine's frozen dataclasses,** field for field, and an adapter converts between them in the worker (`run_csnp()` in `jobs/csnp.py`). The one exception is csnp's `panther`, which the engine's `CsnpInput` doesn't have (above).

## Adding a Service

The order that worked for `csnp`:

1. **The contract,** against a stand-in (#19):
   - the request and result models in `jobs/<service>.py`;
   - the request in `work.py`'s `JobRequest` union, and the result in `JobResult`;
   - a job model in `models.py`, subclassing `JobFields`;
   - until the port exists, a valid request got a `501` and no job, from a row in a table of unavailable services in `work.py`, and its `run_job` case refused to run. `wire-hmmscore` removed that mechanism, with the frontend's handling of it, once no service needed it: a service whose contract comes before its port brings it back, with a requirement of its own.
2. **The form,** against the contract (#20).
3. **The port and its parity goldens,** in the engine (#24).
4. **Wiring:** the `501` goes, `run_job` calls the engine, and the code check against the engine's list lands in the same change (#26).

`refmap` has been through all four: its contract (#30), its form (#35), the engine's port (#63), and its wiring (`wire-refmap`, #40). Its wiring also checks its data at startup and keeps its large results as JSON.

`hmmscore` has been through all four too: its contract (`add-hmmscore-job`, #42), its form (`add-hmmscore-form`, #71), the engine's port (`port-hmmscore`, #81), and its wiring (`wire-hmmscore`). It adds three things to the pattern:

- **A limit that's a setting is checked in the router,** after the model, as a `RequestValidationError` on the field (`_check_residues`, which `treegrafter` shares): the schema is committed, so the model can't hold a value read at startup.
- **A cap on a service's running jobs** (`JobRunner`'s `max_running`, `PANTHER_API_HMMSCORE_MAX_RUNNING`): its job takes the service's place before a worker slot, so a job waiting for the cap holds no worker, and counts as waiting toward `PANTHER_API_MAX_QUEUED_JOBS`. Its keys are `work.Service`, and `JobRunner` refuses any other. It's tested on a `JobRunner` of its own, with a stand-in `run_job`.
- **Settings the work needs reach the worker as `JobOptions`:** hmmscore's `--cpu`, and its time limit, which `work.hmmscore_time_limit` scales with the sequence's residues over the fixed 10,000, never over the configured residue limit (divergence 14).

`treegrafter` went through the pattern in one change (`add-treegrafter-job`), since its engine came first (`adopt-treegrafter`): contract, wiring and form together. It reuses hmmscore's three additions, each with settings of its own:

- **The residue check** is one function in the router, `_check_residues`, given the service and its limit.
- **The time limit** is `work.time_limit(residues, floor, ceiling)`, the same formula with treegrafter's own floor and ceiling (divergence 17).
- **The running caps:** treegrafter has its own cap, `PANTHER_API_TREEGRAFTER_MAX_RUNNING`, and shares a second with hmmscore, `PANTHER_API_HMM_LIBRARY_MAX_RUNNING` (`JobRunner`'s `shared_running`), since each reads a PANTHER HMM library: a job of either runs only when its own cap and the shared one both have room, taken in that order, then a worker slot. A job waiting for either counts as waiting. The tests run them on a `JobRunner` of its own (`tests/runner_helpers.py`).

## Tests

The setup is in [docs/testing/api.md](../docs/testing/api.md), "Tests (pytest)". The traps:

- **A monkeypatch never reaches a worker process.** To change what a job does, patch `panther_api.jobs.runner.run_job` with a module-level function from `tests/job_helpers.py`.
- **`tests/` has no `__init__.py`.** Import shared helpers by their bare name (`from job_helpers import ...`); a test can't import from `conftest.py`.
- **`TestClient` is built on `httpx2`, not `httpx`,** so type a response as `httpx2.Response`.
- **The autouse `fake_tools` fixture** fakes the engine's tool report, so tests pass with or without the tools installed.
- **`TestClient` doesn't go through Uvicorn,** so there's no access log. A test of the request log serves the app with a real Uvicorn server on a free port (`tests/serving.py`).
- **The root logger is at `INFO` once an app has started,** so `caplog` also captures the test client's own request lines, which contain job ids. Select records by `record.name`. The autouse `restore_logging` fixture undoes each app's logging setup after the test.
- **Real jobs** (`tests/test_csnp_scoring.py`, `tests/test_refmap_data.py`, `tests/test_hmmscore_scoring.py`) are marked `tools` and `data`, and skipped where the tools or the data are missing, as natively on Windows. An HMMER program, and EPA-ng, count only at the image's version (`markers.other_hmmer`, `markers.other_epa_ng`); the engine doesn't export EPA-ng's, so `markers.EPA_NG_VERSION` is checked against the engine's lock in `tests/test_markers.py`. CI's `api-image` job runs them: the `refmap` data tests and the `hmmscore` real jobs on both architectures, and the `csnp` real jobs on amd64, with the image's tools and data. The hmmscore tests read the goldens through the engine's `panther_engine.hmmscore.parity`, never the files directly: `tie-pthr35774`'s `cgi.xml` holds the CGI's hash-order pick, not divergence 13's. Run them by hand with the API image's tools, by the command in the testing doc. `tests/test_refmap_jobs.py` runs real `refmap` jobs everywhere, against a made-up data folder written from the engine's golden (`refmap_golden.py`).
- **Keep a success test beside every failure test.** A test that expects an error also passes when everything fails for another reason.

## Running It With Docker

- **The data:** the compose `api` service reads the cSNP data sample, the refmap data and the hmmscore data sample from `.data/`. Fetch them there first; [docs/testing/engine.md](../docs/testing/engine.md), "The cSNP Data Sample", and [docs/testing/api.md](../docs/testing/api.md), "The refmap Data" and "The hmmscore Job", say how. Without a service's data, its jobs fail with the generic error: without the hmmscore sample, every `hmmscore` job does, the `@api` e2e spec and manual QA's TC 4.4 included.
- **In Git Bash, start a `docker run` line with `MSYS_NO_PATHCONV=1`.** Otherwise Git Bash rewrites container paths such as `/data` into Windows paths, and every `csnp` job fails with the generic error.
- **Check that the image was loaded.** If `docker build` warns that the result stays in the build cache, `docker run` starts an older image. Build with `docker buildx build --load`.
- **Don't disturb a developer's running API.** An agent, or a script, testing the image should run it with `docker run` on another port, such as 8001. Never `docker compose down`, `stop` or `up` the repository's project, which may be serving the developer's frontend on port 8000.

## Workflow

- **Plan in `openspec/`.** The change's artifacts and its code go in one pull request. Keep the Notes at the end of `tasks.md` current.
- **Open every pull request against `main`.** CI runs only on pull requests into `main`, and one based on another pull request's branch merges into that branch, not `main`.
- **Record each deliberate difference from the legacy service** as a row in `docs/parity/divergences.md`, before it ships.
