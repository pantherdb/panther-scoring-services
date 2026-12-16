# API Tests

How to run the API, its checks and its tests. Run every command from `api/`. The stack is in [docs/design/api-stack.md](../design/api-stack.md).

## Setup

uv `0.13.6` or later. `pyproject.toml` sets `required-version`, so an older uv refuses to run and says why; update it with:

```sh
uv self update
```

Then install the project. uv downloads Python 3.13 itself if it isn't on the machine:

```sh
uv sync                                # creates .venv from uv.lock, with the dev group
```

In VS Code, install the basedpyright extension and turn off Pylance, so the editor reports the same type errors as CI.

## Before Claiming Anything Works

```sh
uv run ruff check && uv run ruff format --check && uv run basedpyright && uv run pytest
```

## Commands

| Command | What it does |
| ------- | ------------ |
| `uv run fastapi dev --port 8000` | Dev server with reload on port 8000, where the frontend's `/api` proxy sends requests. It finds the app through `[tool.fastapi]` in `pyproject.toml` |
| `uv run ruff check` | Lint, including the `S` security rules |
| `uv run ruff format` / `ruff format --check` | Format files, or only report |
| `uv run basedpyright` | Type check `src/` and `tests/`, strict |
| `uv run pytest` | All tests |
| `uv run python -m panther_api.openapi` | Regenerate `api/openapi.json` from the app |

With the dev server running:

- `http://localhost:8000/api/v1/health` returns `{"status":"ok"}`.
- `http://localhost:8000/api/v1/versions` returns the API, engine and tool versions. Run natively, every tool's `version` is `null`, because the external tools are only in the image.
- `http://localhost:8000/api/v1/csnp/species` returns the species a `csnp` job accepts, with their names. See [The Species List](#the-species-list).
- `http://localhost:8000/api/v1/refmap/organisms` returns the organisms a `refmap` job maps for, with their names and gene counts. See [The Organism List](#the-organism-list). `http://localhost:8000/api/v1/refmap/organisms/ENDPU/classification` returns every gene of one of them with its PANTHER ID, with the refmap data. See [An Organism's Classification](#an-organisms-classification).
- `http://localhost:8000/api/v1/docs` is the interactive documentation.
- `http://localhost:8000/api/v1/openapi.json` is the schema.
- `POST http://localhost:8000/api/v1/jobs` starts a job, and `GET http://localhost:8000/api/v1/jobs/{id}` polls it. See [Try the Jobs by Hand](#try-the-jobs-by-hand).

## Settings

The API reads its settings from environment variables when it starts. An invalid value stops it from starting, with an error naming the variable.

| Variable | Default | Valid | What it sets |
| -------- | ------- | ----- | ------------ |
| `PANTHER_API_JOB_WORKERS` | `2` | an integer ≥ 1 | Worker processes that run jobs. Jobs beyond that wait as `queued` |
| `PANTHER_API_JOB_EXPIRY_SECONDS` | `86400` (24 hours) | an integer ≥ 1 | How long a finished job is kept. After that, polling it gets a 404 |
| `PANTHER_API_RESULTS_BUDGET_MIB` | `256` | an integer ≥ 1 | The memory the finished jobs' results may take, in MiB, each counted by the size of its JSON. When a finishing job takes them over it, the largest results expire first, the oldest first among equal sizes, before their time; failed jobs free nothing, so they stay. A result larger than the budget on its own is still kept, after every other result. See [Limits](#limits) |
| `PANTHER_API_MAX_QUEUED_JOBS` | `50` | an integer ≥ 0 | Jobs that may wait, for a worker or for their service's cap on running jobs. Past that, a submission that would wait gets a `503` and no job is created. See [Limits](#limits) |
| `PANTHER_API_MAX_BODY_BYTES` | `16777216` (16 MiB) | an integer ≥ 1 | The largest request body accepted. A larger one gets a `413`. See [Limits](#limits) |
| `PANTHER_API_CORS_ORIGINS` | empty | comma-separated origins, such as `https://pantherdb.github.io`: a scheme and host, with no path, `*` or trailing `/` | The browser origins allowed to call the API from another site. Empty adds no CORS headers. See [CORS](#cors) |
| `PANTHER_API_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR`, in any case | The lowest level logged. See [Logs](#logs) |
| `PANTHER_API_HMMSCORE_MAX_RESIDUES` | `10000` | an integer from 1 to 10,000 | The most residues an `hmmscore` sequence may have, counting every position `hmmscan` reads but a final `*`. A longer one gets a `422` naming the limit. 10,000 is the product owner's limit, and the most allowed ([divergence 11](../parity/divergences.md)) |
| `PANTHER_API_HMMSCORE_TIME_LIMIT_SECONDS` | `720` | an integer ≥ 1, at least the minimum below | How long an `hmmscore` job of 10,000 residues may run: the most a job gets. A shorter sequence gets less, in proportion to its residues, down to the minimum ([divergence 14](../parity/divergences.md)) |
| `PANTHER_API_HMMSCORE_MIN_TIME_LIMIT_SECONDS` | `120` | an integer from 1 to the time limit | How long an `hmmscore` job of the shortest sequence may run. A job's limit is the minimum, plus the difference between the two times its residues ÷ 10,000, rounded to the nearest second: APOE's 317 residues get 139 s, and 5,000 residues 420 s. It divides by 10,000 whatever `PANTHER_API_HMMSCORE_MAX_RESIDUES` is. A minimum over the time limit stops the API from starting, naming both |
| `PANTHER_API_HMMSCORE_MAX_RUNNING` | `1` | an integer ≥ 1 | `hmmscore` jobs that may run at once. More wait as `queued`, without holding a worker, so other services' jobs still run. They count toward `PANTHER_API_MAX_QUEUED_JOBS` |
| `PANTHER_API_HMMSCORE_CPU` | `0` | an integer ≥ 0 | The `--cpu` of each `hmmscore` job, passed to both `hmmscan` and `hmmsearch`. 0, the default, uses the least memory |
| `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` | `10000` | an integer from 1 to 10,000 | The most residues a `treegrafter` sequence may have, counted as an `hmmscore` one's. A longer one gets a `422` naming the limit ([divergence 16](../parity/divergences.md)) |
| `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` | `720` | an integer ≥ 1, at least the minimum below | How long a `treegrafter` job of 10,000 residues may run ([divergence 17](../parity/divergences.md)) |
| `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` | `300` | an integer from 1 to the time limit | How long a `treegrafter` job of the shortest sequence may run, by hmmscore's formula: APOE's 317 residues get 313 s. A minimum over the time limit stops the API from starting, naming both |
| `PANTHER_API_TREEGRAFTER_MAX_RUNNING` | `1` | an integer ≥ 1 | `treegrafter` jobs that may run at once, as `PANTHER_API_HMMSCORE_MAX_RUNNING` does for `hmmscore` |
| `PANTHER_API_HMM_LIBRARY_MAX_RUNNING` | `1` | an integer ≥ 1 | `hmmscore` and `treegrafter` jobs that may run at once, together, besides each one's own cap: each reads a PANTHER HMM library, and a graft adds EPA-ng. A job of either runs only when its own cap and this one both have room. Jobs waiting for it count toward `PANTHER_API_MAX_QUEUED_JOBS` |

Set one for the native dev server with, for example, `PANTHER_API_JOB_WORKERS=1 uv run fastapi dev --port 8000`, and for the image with `docker run -e PANTHER_API_JOB_WORKERS=1 …`. The compose `api` service sets none, so it uses the defaults. Jobs are kept in memory, and are lost when the API restarts.

The `treegrafter` settings' defaults were checked against five grafts on the server on 2026-12-03, which took 39.6 to 65.7 s (#94). A graft's floor is higher than a search's, since any graft costs `hmmsearch` reading the library, then EPA-ng and EBI's steps (`add-treegrafter-job`, design.md, decision 4).

The five `hmmscore` settings' defaults are starting points: the engine developer sets the server's own once they're measured there with the full library (#68). The time limit's 720 s was scaled from the [library survey](../parity/hmmscore-library-survey.md)'s times ([`add-hmmscore-job`](../../openspec/changes/archive/2026-11-16-add-hmmscore-job/design.md), decision 5); `titin-10000` later took 231 s on the full library at `--cpu 0` (#68). The minimum covers what every search costs, whatever its length: `hmmscan` reads all of `binHmm.h3f` (`wire-hmmscore`, design.md, decision 3). A job's time limit counts from when its search starts, so a job that waited for a worker or for the running cap still has all of it.

At startup, the API checks each release of each service's data with the engine's `check_data()`: the cSNP data, and each PANTHER release the refmap, hmmscore and treegrafter services serve: 19 and 20 for each. If `PANTHER_DATA_DIR` isn't set, or the folder lacks part of a release's data, it logs an error for that release, such as `csnp jobs will fail until the cSNP data is in place: the cSNP data folder … lacks: …` `refmap jobs for PANTHER 19 will fail until the refmap data is in place: the refmap data folder for PANTHER 19, … lacks 1,534 of 1,534 files: …` or `hmmscore jobs for PANTHER 19 will fail until the hmmscore data is in place: the hmmscore data folder for PANTHER 19, … lacks: globals/names.tab, …`, and starts anyway: everything but that release's jobs works without it. The checks are independent, so one release's missing data doesn't stop another's jobs. Natively without the data, expect seven lines: cSNP's, then one for each of refmap's, hmmscore's and treegrafter's two releases, the last `treegrafter jobs for PANTHER 20 will fail until the treegrafter data is in place: …`. With only one release's data in `.data/`, the other's line stays, and its jobs alone fail. The hmmscore data sample passes the check, as the full library does: it holds the same parts. For each refmap release whose data is in place, it also checks the classification JSON built from it, and logs `refmap classifications for PANTHER 19 will fail until the classification JSON is built (panther-engine refmap data build-json --panther 19): …` if any organism's is missing, naming that release ([An Organism's Classification](#an-organisms-classification)).

### CORS

A frontend on another origin, such as the GitHub Pages site, needs `PANTHER_API_CORS_ORIGINS` set to its origin. Set, a request or preflight from a listed origin gets `Access-Control-Allow-Origin`, with `GET`, `POST` and `Content-Type` allowed and `Location` and `Retry-After` exposed; other origins get none, and no credentials are ever allowed. A `413` carries the headers too. To see it:

```bash
PANTHER_API_CORS_ORIGINS=https://pantherdb.github.io uv run fastapi dev --port 8000
curl -si -X OPTIONS http://localhost:8000/api/v1/jobs -H 'Origin: https://pantherdb.github.io' -H 'Access-Control-Request-Method: POST' | grep -i access-control
```

### Limits

Three limits protect the API's memory and its queue. The first two answer with problem details, in fixed text that never repeats the request:

- **A body over `PANTHER_API_MAX_BODY_BYTES` gets a `413`,** "The request body is larger than the API accepts, 16,777,216 bytes.", before it's parsed. A `Content-Length` over the limit is refused without reading the body; a body without one is refused as soon as it passes the limit. The default fits the largest valid request, a `refmap` job of 100,000 IDs of 64 characters, about 13 MB of JSON.
- **A job that would wait past `PANTHER_API_MAX_QUEUED_JOBS` gets a `503`,** "Too many jobs are waiting to run. Try again later.", with `Retry-After: 30`, and no job is created. Up to `PANTHER_API_JOB_WORKERS` jobs run, and up to the cap wait. A job waiting for its service's cap on running jobs, such as a second `hmmscore` job with `PANTHER_API_HMMSCORE_MAX_RUNNING` at 1, counts as waiting, though a worker is free; a job that runs at once on the free worker is never refused. So with the defaults, 51 `hmmscore` jobs are taken, 1 running and 50 waiting, and a `csnp` job still runs beside them. A request is validated first, so an invalid one is still a `422`.
- **The finished jobs' results fit in `PANTHER_API_RESULTS_BUDGET_MIB`.** Each result is counted by the size of its JSON when its job finishes: about 4 MB for a `refmap` job of 100,000 IDs, a few kilobytes for a `csnp` job. A failed job counts nothing, and stays until its time. When a finishing job takes the total over the budget, the largest results expire first, the oldest first among equal sizes, before their 24 hours, so a burst of large jobs expires its own results rather than everyone's small ones. Polling an expired job gets the `404` any expired job gets. The default, 256 MiB, holds about 50 of the largest `refmap` jobs; the server sets the value that suits it. A `refmap` result is kept as the JSON its worker made, and a poll returns those bytes as they are.

To see the `503`, start the dev server with one worker and no waiting allowed, then submit two `tools` jobs at once:

```sh
PANTHER_API_JOB_WORKERS=1 PANTHER_API_MAX_QUEUED_JOBS=0 uv run fastapi dev --port 8000
for i in 1 2; do curl -s -o /dev/null -w '%{http_code}\n' localhost:8000/api/v1/jobs -H 'Content-Type: application/json' -d '{"service": "tools", "input": {}}'; done
```

The first gets `202`; the second gets `503` if it arrives while the first is still running, as it does while the first job starts the worker. To see the `413`, send a body over the limit with `PANTHER_API_MAX_BODY_BYTES=100`.

### Logs

The API writes its log to standard error, one line per record: a UTC timestamp, the level, the logger, and the message. Its own lines and Uvicorn's request lines share the format, from the time the app has started; Uvicorn's first two lines, before that, keep Uvicorn's format. Read it with `docker compose logs api`, or `docker logs <container>`. A job's run, at `INFO`:

```text
2026-11-04T17:02:13.415Z INFO uvicorn.access: 172.18.0.1:51230 - "POST /api/v1/jobs HTTP/1.1" 202
2026-11-04T17:02:54.611Z INFO panther_api.jobs.runner: Job 9c1e2f4a-… csnp, HUMAN, 347 residues, 3 substitutions: succeeded, waited 0.0 s, ran 41.2 s
2026-11-04T17:03:10.002Z INFO uvicorn.access: 172.18.0.1:51234 - "POST /api/v1/jobs HTTP/1.1" 422
```

What each level writes:

| Level | What's logged |
| ----- | ------------- |
| `DEBUG` | Everything below, plus a line when each job is submitted, and every request |
| `INFO` | One line per job when it finishes, with its service, the size of its input, its status, its wait and its run time. Every request except the routine ones below |
| `WARNING` | Submissions refused because the queue is full, with the number of jobs and the cap, at most once a minute |
| `ERROR` | A job that failed unexpectedly or whose worker died, and a startup without a service's data |

- **Routine requests are left out below `DEBUG`:** a health check (`GET /api/v1/health`) or a poll (`GET /api/v1/jobs/{id}`) answered with a 2xx. A failed health check, a poll that gets a `404`, and every submission are logged. A submission's line is the only one at `INFO` with the client's address.
- **The client's address is the one the API sees:** behind a proxy, the proxy's, unless Uvicorn trusts the proxy's forwarded headers. `fastapi run` trusts them from `127.0.0.1` only; set `FORWARDED_ALLOW_IPS` to the proxy's address to trust it. That's the server's setting (#34).
- **Uvicorn's `--no-access-log` is respected:** if Uvicorn starts without an access log, the API leaves it off.
- **An unexpected error's traceback is logged once in ten minutes.** While every job fails the same way, such as while the data is missing, the first job's line has the traceback, and each repeat ends `(same error as job <id>, seen <n> times since <time>)`. An error is the same when its type and the place it was raised are, whatever its message: a time limit's message names the limit, which differs from job to job.
- **Refusals at most once a minute.** While the queue stays full, the first refused submission is logged, and the next line, a minute or more later, counts the ones since: `Refused 37 jobs since <time>, the last a csnp job: …`.
- **No submitted values.** A job's line gives sizes and the species or organism code, never a sequence, a substitution or an ID. A rejected value isn't logged either, nor is the engine's message for an input error: the line says `failed 422, the engine couldn't process the input`, and the job has the message. A traceback has the exception's message as the engine raised it; keeping submitted values out of those is the engine's rule.
- **How much:** about 200 bytes a job at `INFO`. `DEBUG` adds a line for every poll, about one a second for each job a browser is waiting on; use it to look into something, then set it back.
- **Its size on a server:** Docker keeps a container's log until the container is removed. Cap it with the `json-file` driver's options, such as `--log-opt max-size=10m --log-opt max-file=5` on `docker run`, or `logging:` in a compose file. That's the server's setting, not the API's.

## Running the API in the Image

The root `Dockerfile`'s `api` stage serves the API with the engine and the pinned external tools, as it will be deployed. Run it from the repository root, not `api/`:

```sh
docker compose up --build api          # build the image and serve on localhost:8000; Ctrl+C stops it
docker compose down                    # remove the container
```

- **It's for the frontend to call,** through its dev proxy, with the real tools: `/api/v1/versions` then reports each tool's pinned version. It has no source mount and no reload, so rerun with `--build` after changing `api/` or `engine/`. Develop the API itself with the native dev server above.
- **It reads the data folder,** `.data/` at the repository root, mounted read-only at `/data` with `PANTHER_DATA_DIR=/data`, as the `engine` service does. `csnp` jobs need the cSNP data sample there, `refmap` jobs the refmap data, and `hmmscore` jobs the hmmscore data sample: see [The Data Sample](#the-data-sample), [The refmap Data](#the-refmap-data) and [The hmmscore Data Sample](#the-hmmscore-data-sample).
- **Both use port 8000.** Run one at a time.
- **Name the service.** A bare `docker compose up` also runs the `engine` service's checks.
- **To wait for it in a script,** use `curl --retry 30 --retry-all-errors --retry-delay 1 localhost:8000/api/v1/health`. Docker's port proxy accepts the connection before the app listens, so the first requests get an empty reply, not a refused connection, and `--retry-connrefused` doesn't retry them. CI's `api-image` job waits this way.

## Try the Jobs by Hand

There are four jobs: the built-in `tools` job, `csnp`, which scores coding SNPs ([below](#the-csnp-job)), `refmap`, which maps protein IDs to PANTHER IDs ([The refmap Job](#the-refmap-job)), and `hmmscore`, which scores a protein against PANTHER's HMM library ([The hmmscore Job](#the-hmmscore-job)). In a `tools` job, a worker process runs the engine's tool report and returns each tool's version. It checks that the API, the worker pool, the engine and the tools work together. Start the API in the image, so the tools are there, from the repository root:

```sh
docker compose up --build api
```

**From the docs page:** open `http://localhost:8000/api/v1/docs`.

1. Open **POST /api/v1/jobs**, choose **Try it out**, set the body to `{"service": "tools", "input": {}}`, and choose **Execute**. The response is `202`, with a `location` header and the job, `queued` or `running`. Copy its `id`.
2. Open **GET /api/v1/jobs/{job_id}**, choose **Try it out**, paste the `id`, and choose **Execute**. Repeat until `status` is `succeeded`, a second or two after the first job, which starts a worker.

**With curl,** in a second terminal (a POSIX shell; on Windows, the WSL2 shell):

```sh
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' -d '{"service": "tools", "input": {}}'
curl -s localhost:8000/api/v1/jobs/<id>      # the id from the job, or the path from its location header
```

A finished job looks like this:

```json
{
  "id": "c56f34dc-cf36-429d-83d9-dcac03e46957",
  "service": "tools",
  "status": "succeeded",
  "created_at": "2026-10-30T00:32:00.020522Z",
  "started_at": "2026-10-30T00:32:00.021159Z",
  "finished_at": "2026-10-30T00:32:01.540021Z",
  "result": {
    "tools": [
      { "name": "blastp", "version": "2.17.0" },
      { "name": "hmmscan", "version": "3.4" },
      { "name": "hmmsearch", "version": "3.4" },
      { "name": "epa-ng", "version": "0.3.8" }
    ]
  },
  "error": null,
  "versions": { "api": "0.1.0", "engine": "0.1.0", "tools": ["… as GET /api/v1/versions …"], "data": [] }
}
```

`GET /api/v1/versions` lists, in `data`, every PANTHER release each service serves, with `default` true for the one a request that names none reads: cSNP's frozen PANTHER 9 data, PANTHER 19 and 20 for refmap, hmmscore and treegrafter, with 20 the default from PANTHER 20's release on 2026-12-15. They're the releases the engine serves, read from the engine at startup, not a check that the data is there. A job's `versions.data` has only the entry of the release it read, such as `[{ "service": "refmap", "panther": "20", "default": true }]` for a `refmap` job that names no release, and a `tools` job, which reads no data, has none.

### The PANTHER Release

Every `csnp`, `refmap`, `hmmscore` and `treegrafter` input takes an optional `panther`, the PANTHER release whose data the job reads, as a string (`add-panther-20`). cSNP takes only `"9"`, its frozen data. refmap, hmmscore and treegrafter take the releases the engine serves for them: `"19"` and `"20"` for each; left out, a job reads the service's default release, 20 from PANTHER 20's release, and the schema gives both. Any other value, a number included, is a `422` on `panther` naming the releases, such as "The PANTHER release must be one that hmmscore serves: 19 or 20.", without the value. A `tools` input refuses the field, as any field it doesn't take. The PANTHER website names the release on every call, so a change of the default never changes what it shows. The refmap routes take it as `?panther=`; one refmap doesn't serve is a `404` naming the releases. The examples below name it.

What else to try:

- **The worker processes:** `docker compose top api` lists the API's process and, once a job has run, a worker started by `multiprocessing` (`spawn`).
- **Errors:** an unknown `service`, or an `input` with a field it doesn't take, gets a `422` problem listing the field. `GET /api/v1/jobs/not-a-real-id` gets a `404` problem.
- **Natively:** the same steps work against `uv run fastapi dev --port 8000` in `api/`, but every tool's `version` is `null`, because the tools are only in the image.

### The cSNP Job

A `csnp` job scores one protein's substitutions with the engine's PANTHER-PSEP port: a worker runs `blastp` and reads the cSNP data. The input rules are in `openspec/specs/scoring-input/`.

#### The Data Sample

The API reads the cSNP data from `PANTHER_DATA_DIR`, which its workers inherit. The compose `api` service mounts `.data/` there, so fetch the cSNP data sample into `.data/` once (157 MB; running it again downloads nothing), from `engine/`:

```sh
uv run panther-engine csnp sample fetch --data-dir ../.data
```

[engine.md](engine.md#the-csnp-data-sample) says what the sample holds, and how to fetch it through compose instead. Then start the API with `docker compose up --build api`. Without the sample, every `csnp` job fails with the generic `500` described below.

The sample holds 16 of the library's families, but the whole PANTHER9 BLAST database. So a protein whose family isn't in the sample still gets its family, and each substitution gets "Not scored: No PANTHER family for input sequence", as the legacy service said for a family without its library files. Use a protein of the sample's families, such as the release sample's P26439 below, or the form's example, human APOE (`PTHR18976`), whose scores from the legacy scripts are in `engine/tests/golden/csnp/example/apoe.out`.

#### A Job That Succeeds

The first protein of the release sample, P26439 (family `PTHR10366`), with three of its substitutions. From the repository root:

```sh
sequence=$(sed -n 2p engine/tests/golden/csnp/release/sample.fasta)
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d "{\"service\": \"csnp\", \"input\": {\"sequence\": \"$sequence\", \"substitutions\": [\"A10E\", \"G15D\", \"S213G\"], \"species\": \"HUMAN\", \"panther\": \"9\"}}"
curl -s localhost:8000/api/v1/jobs/<id>
```

The job takes a few seconds; the first one also starts a worker. Its `result` holds the scores the legacy service gave, as the engine's goldens record them (spec §7.3):

```json
{
  "family": "PTHR10366",
  "scores": [
    { "substitution": "A10E", "age": 220, "message": "possibly damaging", "pdel": "0.50" },
    { "substitution": "G15D", "age": 4200, "message": "probably damaging", "pdel": "0.95" },
    { "substitution": "S213G", "age": 91, "message": "probably benign", "pdel": "0.19" }
  ]
}
```

A substitution that can't be scored is still a row, such as `M1V` with "Not scored: Invalid substitution" and a `null` `age` and `pdel`. A species with no hit, such as `PLAF7` for this protein, gives a `null` `family`.

#### A Job That Fails

A request the API accepts can still fail in its worker, in one of two ways:

- **An input error: `422`.** The engine found a problem with the input as a whole that only it can find, and says what to fix. For `csnp`, that's a sequence `blastp` can't read, such as `1234567890` (divergence 8 in [docs/parity/divergences.md](../parity/divergences.md)). The job's `detail` is the engine's message, as it is:

  ```json
  {
    "status": "failed",
    "result": null,
    "error": {
      "type": "about:blank",
      "title": "Unprocessable Content",
      "status": 422,
      "detail": "The sequence can't be read as a protein sequence. Use one-letter residue codes, such as MKVL."
    }
  }
  ```

- **Anything else: `500`.** A bug, missing data or a `blastp` failure. The job says only "The job hit an unexpected error and could not complete.", and the API's log has the job's line with the exception's traceback (`docker compose logs api`). To see one, run a second container without the data, on another port, and submit the P26439 job above to port 8001:

  ```sh
  docker compose run --rm -p 8001:8000 -e PANTHER_DATA_DIR=/nowhere api
  ```

Both are logged as the job's one line ([Logs](#logs)): an input error at `INFO`, as `failed 422, the engine couldn't process the input`, without the engine's message or a traceback; anything else at `ERROR`, with the traceback the first time in ten minutes.

#### The Species List

`GET /api/v1/csnp/species` lists the 85 species a `csnp` job's `species` may name, with their scientific names, in the engine's order (`panther_engine.csnp.SPECIES_NAMES`). The form's species dropdown reads it. It needs no data, so it works natively too:

```sh
curl -si localhost:8000/api/v1/csnp/species
```

It starts like this, and goes on for 83 more, `{"code": "HUMAN", "name": "Homo sapiens"}` among them:

```json
[
  { "code": "ANOCA", "name": "Anolis carolinensis" },
  { "code": "ANOGA", "name": "Anopheles gambiae" },
  "…"
]
```

The response has `Cache-Control: public, max-age=3600`: the list changes only with a new image. The request's `species` stays a plain string in the schema, with no enum; the API checks it against the same codes (`add-csnp-species-list`, design.md, decision 2).

#### Requests That Are Refused

An invalid request gets the `422` validation problem, which names each failing field and never repeats its value, and no job is created. A `species` must also be one of the 85 species in cSNP's data (`panther_engine.csnp.SPECIES_CODES`, the codes [the species list](#the-species-list) gives): `ZZZZZ` gets "cSNP scoring has no sequences for this species. …" on `species`. Here `species` isn't a species code and `substitutions` is empty:

```sh
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d '{"service": "csnp", "input": {"sequence": "MKVLWAALLV", "substitutions": [], "species": "human; id"}}'
```

```json
{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Request validation failed",
  "errors": [
    { "loc": ["body", "csnp", "input", "substitutions"], "msg": "List should have at least 1 item after validation, not 0", "type": "too_short" },
    { "loc": ["body", "csnp", "input", "species"], "msg": "The species must be a PANTHER species code of 1 to 5 upper-case letters or digits, such as HUMAN.", "type": "value_error" }
  ]
}
```

### The refmap Job

A `refmap` job maps protein IDs, such as UniProt accessions, to PANTHER IDs for one organism, with the engine's port of `map_panther.pl`: a worker reads the organism's classification file. Its contract and input rules are in `openspec/specs/scoring-jobs/` and `openspec/specs/scoring-input/`.

#### The refmap Data

The API reads the refmap data, each PANTHER release's generic mapping release, from `PANTHER_DATA_DIR`, under `refmap/<release>/`: one classification file per organism, and `stats`. That's 1,534 files and 523 MB for 19, and 1,458 files and about 500 MB for 20. The compose `api` service mounts `.data/` there, so fetch each release into `.data/` once, from `engine/`. 19 downloads 157 MB, and 20 149 MB; run again, each downloads nothing and checks the files:

```sh
uv run panther-engine refmap data fetch --panther 19 --data-dir ../.data
uv run panther-engine refmap data fetch --panther 20 --data-dir ../.data
uv run panther-engine refmap data verify --panther 20 --data-dir ../.data    # checks every file against the manifest
```

Without a release's data, every `refmap` job for that release fails with the generic `500`, and the API logs why at startup ([Settings](#settings)). The other release's jobs still work.

#### The Organism List

`GET /api/v1/refmap/organisms?panther=19` lists the 1,533 organisms a `refmap` job's `organism` may name in PANTHER 19, in the engine's order (by code), each with its name and its gene counts: the genes in its classification file, and how many of them have a PANTHER ID. `?panther=20` lists PANTHER 20's 1,457, 143 of 19's organisms among them no longer, and 67 new. Without `?panther=`, it lists the default release's. The form's organism selector reads it. It needs no data, so it works natively too:

```sh
curl -si 'localhost:8000/api/v1/refmap/organisms?panther=19'
```

ENDPU's entry is among them:

```json
{ "code": "ENDPU", "name": "Endocarpon pusillum", "genes": 9228, "genes_with_panther_id": 7665 }
```

The response has `Cache-Control: public, max-age=3600`: the list changes only with a new image. PANTHER's own 143 genomes, such as `HUMAN`, aren't in the generic mapping data, so they aren't listed (#52).

#### An Organism's Classification

`GET /api/v1/refmap/organisms/{code}/classification` gives every gene of one listed organism with its PANTHER ID, in the shape of a `refmap` job's result: one mapping per line of its classification file, in the file's order, with `null` where the file says `NOHIT` (#72). A repeated ID appears once for each of its lines, where a job gives the last line's value each time; the published files repeat none. The PANTHER website uses it as the reference list of an overrepresentation analysis against a whole proteome, where it read data.pantherdb.org's `generic_mapping/panther_classification/<long name>`.

The API doesn't build the response: it sends a gzipped JSON file per organism, built ahead of time from the classification files by the engine, a piece at a time from disk. Build them for each release once its refmap data is fetched, from `engine/` (about a minute each, 176 MB for 19, at `refmap/<release>/classification_json/<code>.json.gz`), or on any machine with the data, such as the HPC system, and copy the folder beside `panther_classification/` (to a running server, as [the runbook](../deployment/runbook-server.md#the-apis-data) says, so no file is half-written while it's served):

```sh
uv run panther-engine refmap data build-json --panther 19 --data-dir ../.data
uv run panther-engine refmap data build-json --panther 20 --data-dir ../.data
```

Then:

```sh
curl -si 'localhost:8000/api/v1/refmap/organisms/ENDPU/classification?panther=19' --compressed
```

```json
{ "organism": "ENDPU", "mappings": [{ "id": "U1GLA3", "panther_id": "PTHR47338:SF27" }, { "id": "U1GCM7", "panther_id": "PTHR19303:SF62" }, …] }
```

ENDPU gives 9,228 mappings, about 390 KB of JSON (66 KB gzipped); ARAVE, the largest, 246,021, about 10.6 MB (1.5 MB gzipped). A client that sends `Accept-Encoding: gzip`, as `curl --compressed` and browsers do, gets the file as it is, with `Content-Encoding: gzip`; any other gets it decompressed as it's sent. Nothing is kept in memory, and no `Cache-Control` or `ETag` is sent. A code not in the list, such as `HUMAN` or `endpu`, gets a `404` problem; without the built file, a listed code gets the generic `500`, logged at most once in ten minutes, and the startup log says which files are missing (`refmap classifications will fail until the classification JSON is built …`).

#### A Job That Maps

The form's example, six IDs from the release's own test list for the lichen *Endocarpon pusillum*, from the repository root:

```sh
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d '{"service": "refmap", "input": {"organism": "ENDPU", "ids": ["U1G4Q5", "U1GCA1", "U1HRR6", "U1GLV9", "U1GJ40", "U1HQ27"], "panther": "19"}}'
curl -s localhost:8000/api/v1/jobs/<id>
```

The job takes under a second once a worker has started. Its `result` names the organism, and gives one mapping per ID, in the order submitted, as `map_panther.pl` gives them (`engine/tests/golden/refmap/out/test_geneList.out`): three subfamilies, two families, and an ID with no PANTHER ID, whose `panther_id` is `null` where the legacy service said `NOHIT`:

```json
{
  "organism": "ENDPU",
  "mappings": [
    { "id": "U1G4Q5", "panther_id": "PTHR11360:SF130" },
    { "id": "U1GCA1", "panther_id": "PTHR21058:SF0" },
    { "id": "U1HRR6", "panther_id": "PTHR42765:SF2" },
    { "id": "U1GLV9", "panther_id": "PTHR28011" },
    { "id": "U1GJ40", "panther_id": "PTHR13401" },
    { "id": "U1HQ27", "panther_id": null }
  ]
}
```

With `"panther": "20"`, the same six IDs map in PANTHER 20, as `map_panther.pl` gave them on 20's files (`engine/tests/golden/refmap/20/out/test_geneList.out`): `U1GCA1` to `PTHR21058:SF3` and `U1GJ40` to the subfamily `PTHR13401:SF3`, and the other four as in 19. The job's `versions.data` names refmap's PANTHER 20.

Each ID is looked up exactly as given, not trimmed or upper-cased, and a repeated ID gets a mapping each time. An ID the organism doesn't have is a `null` mapping, not an error. A job of 100,000 IDs runs in about 3 seconds, and its result is kept as about 4 MB of JSON, within the results budget ([Limits](#limits)).

#### Requests That Are Refused (refmap)

An invalid request gets the `422` validation problem, without the submitted values, and no job is created. `organism` must be one of the codes [the organism list](#the-organism-list) gives (`panther_engine.refmap.ORGANISM_CODES`): It's checked against the organisms of the input's release: `HUMAN`, though of the right shape, gets "The organism must be the code of an organism refmap maps for in PANTHER 19, such as ENDPU." on `organism`. When `panther` itself is refused, only the organism's shape is checked, so the input gets one error, on `panther`. Each of `ids` must be 1 to 64 printable ASCII characters with no whitespace, and there can be up to 100,000.

A `422` lists at most the first 100 failing fields, for any service; when there are more, its `detail` says how many there were in all, such as "Request validation failed: 100,000 fields are invalid, and the first 100 are listed." A list of 100,000 bad IDs is checked in one pass, so its `422` takes about as long as a valid list's (#41). Here the organism is `HUMAN` and the second ID holds two:

```sh
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d '{"service": "refmap", "input": {"organism": "HUMAN", "ids": ["P04217", "P04217 P01023"]}}'
```

```json
{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Request validation failed",
  "errors": [
    { "loc": ["body", "refmap", "input", "organism"], "msg": "The organism must be the code of an organism refmap maps for in PANTHER 19, such as ENDPU.", "type": "value_error" },
    { "loc": ["body", "refmap", "input", "ids", 1], "msg": "Each ID must be 1 to 64 printable ASCII characters, with no spaces, such as P04217.", "type": "value_error" }
  ]
}
```

### The hmmscore Job

An `hmmscore` job scores one protein against the HMM library of the PANTHER release it names, 19 or 20, with the engine's port of `scoreAlignXml.cgi`: a worker runs `hmmscan` against the library, takes the legacy best hit, then runs `hmmsearch` with that hit's model for the alignment. Its contract was set by the archived [`add-hmmscore-job`](../../openspec/changes/archive/2026-11-16-add-hmmscore-job/), and its input rules are in `openspec/specs/scoring-input/`.

#### The hmmscore Data Sample

The API reads each release's HMM library from `PANTHER_DATA_DIR`, under `hmmscore/<release>/`. For development and CI, that's each release's data sample, laid out as the full library is, among its families the form's example's: 19's has 14 whole families (33 MB, 135 MB unpacked), and 20's 16 (39 MB, 160 MB unpacked). The compose `api` service mounts `.data/` there, so fetch each into `.data/` once, from `engine/`:

```sh
uv run panther-engine hmmscore sample fetch --panther 19 --data-dir ../.data
uv run panther-engine hmmscore sample fetch --panther 20 --data-dir ../.data
```

[engine.md](engine.md#the-hmmscore-data-sample) says what the sample holds, and how to fetch it through compose instead. The hosting server needs the full library, 67 GB ([the runbook](../deployment/runbook-server.md#the-apis-data)). Without either, every `hmmscore` job fails with the generic `500`, and the API logs why at startup ([Settings](#settings)).

#### A Job That Scores

The form's example, human APOE (P02649), from the repository root:

```sh
sequence=$(grep -v '>' engine/tests/golden/hmmscore/example/apoe.fasta | tr -d '\n')
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d "{\"service\": \"hmmscore\", \"input\": {\"sequence\": \"$sequence\", \"panther\": \"19\"}}"
curl -s localhost:8000/api/v1/jobs/<id>
```

On the sample, the search takes about a second, and the first job also starts a worker process, so expect a few seconds in all. The job's `result` is the best hit, as `scoreAlignXml.cgi` gave it, with its name from `names.tab` and `hmmsearch`'s alignment, and its `versions.data` names hmmscore's PANTHER 19:

```json
{
  "hit": {
    "panther_id": "PTHR18976:SF2",
    "name": "APOLIPOPROTEIN E",
    "evalue": "2.2e-133",
    "score": "439.0",
    "alignment": ">> sequence  \n   #    score  bias  c-Evalue  i-Evalue hmmfrom  hmm to    alifrom  ali to …"
  }
}
```

The full library gives the same hit, with an E-value of `7e-131`: an E-value depends on the models searched. With `"panther": "20"`, the job scores against 20's sample and gives the hit of 20's golden: the same subfamily, at `482.9` bits and an E-value of `1.3e-146`, and its `versions.data` is `[{ "service": "hmmscore", "panther": "20", "default": true }]`, 20 being the default from PANTHER 20's release. A sequence that matches no family, or whose best hit's E-value is over 1e-3, succeeds with `{"hit": null}`, as the legacy service applied its cutoff. A tool that fails, or a missing library, fails the job with the generic `500`, and the details go only to the log.

Each job's search has a time limit that grows with its length ([Settings](#settings)). Past it, the running tool is killed, and the job fails with an `error` of status `503`, since a short query gets there only on a busy server ([divergence 14](../parity/divergences.md)):

```json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The search took longer than this service allows. The server may be busy: try again later, or with a shorter sequence."
}
```

The log has its finish line at `WARNING`, without a traceback, such as `Job <id> hmmscore, PANTHER 19, 317 residues: failed 503, past its time limit of 139 s, waited 0.0 s, ran 139.0 s`. On the sample, a search finishes within a second, the least the setting allows, so a job can't be made to reach its limit here; the API's tests cover it.

#### Requests That Are Refused (hmmscore)

An invalid request gets the `422` validation problem, without the submitted sequence, and no job is created. The sequence is normalised as a `csnp` one is: trimmed, one FASTA header removed, whitespace removed and upper-cased. Then it may hold only letters, `.`, `_`, `~` and `*`, which HMMER 3.1b2 and 3.4 score alike, and at least one letter; one with none gets "The sequence has no residues." Anything else, such as `-` or a digit, is refused ([divergence 12](../parity/divergences.md)). It may have at most `PANTHER_API_HMMSCORE_MAX_RESIDUES` residues, 10,000 by default, counting every character but a final `*`; a longer one gets "The sequence has more than 10,000 residues." Here the sequence has a digit:

```sh
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d '{"service": "hmmscore", "input": {"sequence": "MKVLWAALLV1TFLAGCQAKV"}}'
```

```json
{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Request validation failed",
  "errors": [
    { "loc": ["body", "hmmscore", "input", "sequence"], "msg": "The sequence must be one-letter residue codes, the letters A to Z, and may also hold . _ ~ and *. Remove any -, digit, other punctuation or other character.", "type": "value_error" }
  ]
}
```

### The treegrafter Job

A `treegrafter` job grafts one protein onto its PANTHER family's tree, with EBI's `treegrafter`, which the engine adopts: a worker runs `hmmsearch` against the TreeGrafter library of the PANTHER release the job names, takes the best family, places the sequence in that family's tree with EPA-ng, and reads the graft node's PAINT annotations. Its contract is `add-treegrafter-job`'s, and its input rules are in `openspec/specs/scoring-input/`.

#### The treegrafter Data

The API reads each release's library and annotation release from `PANTHER_DATA_DIR`, under `treegrafter/19/` and `treegrafter/20/`. For development, that's the engine's committed fixture of three families for each release, among them the form's example's. The compose `api` service mounts `.data/` there, so install both into `.data/` once, from `engine/`:

```sh
uv run panther-engine treegrafter data install-fixture --data-dir ../.data --panther 19
uv run panther-engine treegrafter data install-fixture --data-dir ../.data --panther 20
```

Only the fixture's three families graft: any protein outside them gets no hit. For anything else, fetch the full library and the current release instead, 3.07 GB to download ([engine.md](engine.md#the-treegrafter-data)); `install-fixture` refuses a folder that holds it. The hosting server needs the full library ([the runbook](../deployment/runbook-server.md#the-treegrafter-data)). Without either, every `treegrafter` job fails with the generic `500`, and the API logs why at startup ([Settings](#settings)).

#### A Job That Grafts

The form's example, human APOE (P02649), from the repository root:

```sh
sequence=$(grep -v '>' engine/tests/golden/treegrafter/example/apoe.fasta | tr -d '\n')
curl -si localhost:8000/api/v1/jobs -H 'Content-Type: application/json' \
  -d "{\"service\": \"treegrafter\", \"input\": {\"sequence\": \"$sequence\", \"panther\": \"19\"}}"
curl -s localhost:8000/api/v1/jobs/<id>
```

On the fixture, a graft takes a few seconds, and the first job also starts a worker process. The job's `result` is the engine's graft, field for field, and the date of the annotation release it read; its `versions.data` names treegrafter's PANTHER 19:

```json
{
  "hit": {
    "panther_id": "PTHR18976:SF2",
    "node_id": "AN163",
    "graft_point": "PTN002498710",
    "go_terms": ["GO:0005543", "GO:0008203", "…"],
    "protein_class": "PC00052",
    "score": "172.6",
    "evalue": "5.7e-47",
    "domain_score": "172.4",
    "domain_evalue": "6.8e-47",
    "hmm_from": 11, "hmm_to": 359, "ali_from": 1, "ali_to": 306, "env_from": 1, "env_to": 311
  },
  "annotations": "2026-08-28"
}
```

With `"panther": "20"`, on 20's fixture, the example grafts to the same subfamily at `AN113` in 20's tree, the job's `annotations` is `2026-12-15`, and its `versions.data` names treegrafter's PANTHER 20.

A sequence in a family whose tree it can't be placed in, such as one of PTHR11034's in 19, gets the family alone, with `null` `node_id`, `graft_point` and `protein_class` and no GO terms. One that matches no family succeeds with `"hit": null`. A tool that fails, or missing data, fails the job with the generic `500`, and the details go only to the log. Past its time limit ([Settings](#settings)), the job fails with an `error` of status `503` and the `detail` "The graft took longer than this service allows. The server may be busy: try again later, or with a shorter sequence.", and the log's finish line is a `WARNING` naming the limit.

#### Requests That Are Refused (treegrafter)

As for `hmmscore`, with one difference: the sequence may hold only letters, `.`, `_` and `*`, so `~` is refused as well as `-` ([divergence 15](../parity/divergences.md)), with "The sequence must be one-letter residue codes, the letters A to Z, and may also hold . _ and *. Remove any ~, -, digit, other punctuation or other character." It may have at most `PANTHER_API_TREEGRAFTER_MAX_RESIDUES` residues, 10,000 by default. The errors' `loc` is `["body", "treegrafter", "input", "sequence"]`.

`docker compose down` stops the API, and its jobs with it.

## The OpenAPI Schema

`api/openapi.json` is the frontend ↔ api contract: the frontend generates its TypeScript types from it. It must always match what the app serves, and `tests/test_openapi.py` fails when it doesn't.

After any change to a route, a request or response model, or an error response, regenerate it and commit it in the same pull request:

```sh
uv run python -m panther_api.openapi
```

On Windows, the export writes CRLF line endings. Git stores the file with LF (`.gitattributes`), and the test reads it in text mode, so git's "CRLF will be replaced by LF" warning is harmless.

## Tests (pytest)

Tests live in `tests/` and call the app through FastAPI's `TestClient`, so no server needs to be running. Only the tests in `tests/test_csnp_scoring.py`, `tests/test_refmap_data.py`, `tests/test_hmmscore_scoring.py` and `tests/test_treegrafter_scoring.py` need the tools or data; see [Tests With the Tools and Data](#tests-with-the-tools-and-data).

- **The `client` fixture** in `tests/conftest.py` gives a client for a fresh app.
- **`TestClient` is built on `httpx2`, not `httpx`** (Starlette 1.x). Type a test's responses as `httpx2.Response`; `httpx.Response` fails the type check. `fastapi[standard]` installs both.
- **To test with a throwaway route**, build the app with `create_app(router)` from `panther_api.main`: the router is included under `/api/v1`, like the app's own.
- **No test runs the external tools,** except those marked `tools` (below). The app reads the tool versions once when it starts, through the engine's `report_tools()`. The autouse `fake_tools` fixture in `tests/conftest.py` replaces it with a report of all four tools at made-up paths, so tests give the same results with or without the tools installed. To test another report, patch `panther_api.versions.report_tools` again in the test, then build the app with `TestClient(create_app())`: the `client` fixture's app has already read the fake. The `api-image` CI job checks the real tools.
- **Share test helpers through their own module,** such as `tests/job_helpers.py`, imported by its bare name (`from job_helpers import ...`). `tests/` has no `__init__.py`, so a test can't import from `conftest.py`.
- **A monkeypatch never reaches a worker process.** Jobs run in `spawn` workers, which import every module afresh. To change what a job does, patch `panther_api.jobs.runner.run_job` with a module-level function from `tests/job_helpers.py`. The pool pickles it by reference, and the workers find it because they inherit the test process's `sys.path`. Anything else a worker needs goes in an environment variable set before the first job, since workers start when the first job is submitted. `score_with_a_fake_engine` in `tests/job_helpers.py` runs the real `run_job` with the engine's cSNP, hmmscore and treegrafter `score()` replaced in the worker, so a `csnp`, `hmmscore` or `treegrafter` job succeeds without BLAST+, HMMER, EPA-ng or data; an `hmmscore` hit's alignment, and a graft's score, name the options it was given.
- **An exception a job raises must pickle.** It crosses back from the `spawn` worker, so the pool pickles it there and rebuilds it in the API's process, by calling its class with its `args`. Make it a plain `Exception` subclass raised with one argument, its message, as the engine's `TimeLimitError` is. An exception whose `__init__` takes other arguments can't be rebuilt, and the API gets another error than the one the job raised (`wire-hmmscore`).

Run one file, or one test by name:

```sh
uv run pytest tests/test_health.py
uv run pytest -k "outside_the_prefix"
```

### Tests With the Tools and Data

`tests/test_csnp_scoring.py` runs real `csnp` jobs end to end: the API, a `spawn` worker, the engine, `blastp` and the cSNP data sample. It submits the release sample's three proteins with their substitutions, and checks each job's scores against the engine's goldens (`engine/tests/golden/csnp/`, spec §7.3). It submits the form's example, human APOE, as the form sends it, and checks its four scores against the legacy scripts' (`example/apoe.out`). It also checks a species with no hit and a sequence `blastp` can't read.

`tests/test_refmap_data.py` runs real `refmap` jobs against each release's refmap data: on 19, the form's example, checked against `map_panther.pl`'s golden, and a job of 100,000 of ARAVE's own IDs, checked against the engine, whose kept result must stay under 8 MB and whose poll must take under 2 seconds; on 20, its own ENDPU test list, 450 IDs, checked against 20's golden; and on both, the form's example, one job per release, each with that release's mappings. With a release's classification JSON built ([An Organism's Classification](#an-organisms-classification)), it also fetches every organism's classification in that release, gzipped and not, and checks it against the engine's reading of the file, about 50 s for 19 and 30 s for 20; without the JSON, that release's test is skipped. It needs no tools. `tests/test_refmap_jobs.py` runs the same kind of jobs everywhere, against a made-up data folder holding only ENDPU's file, written from the golden.

`tests/test_hmmscore_scoring.py` runs real `hmmscore` jobs: the API, a `spawn` worker, the engine, HMMER 3.4 and each release's hmmscore data sample. On 19, it submits three of the engine's golden cases, the form's example (`apoe`), a sequence with no hit (`no-hit`) and one whose family and subfamily tie (`tie-pthr35774`, [divergence 13](../parity/divergences.md)), and checks each job's result against the golden. On 20, it submits 20's `apoe`, `no-hit` and its tie, `tie-pthr34812`, against 20's goldens; `apoe` must give 20's score, not 19's. It reads each case's sequence and expected result through the engine's `panther_engine.hmmscore.parity` (`read_cases`, `Case.sequence`, `expected_result`, and `golden_folder` for 20's), from `engine/tests/golden/hmmscore/parity/` and `engine/tests/golden/hmmscore/20/parity/`, which gives the sample's arm64 results on arm64. It also calls `run_hmmscore` with a time limit of a millisecond, beside one with time enough, and checks the engine's `TimeLimitError`. The seven took 13 s in the amd64 image, under emulation on an arm64 Mac.

`tests/test_treegrafter_scoring.py` runs real `treegrafter` jobs: the API, a `spawn` worker, the engine, `hmmsearch`, EPA-ng and the engine's committed fixture, which a pytest fixture installs in a temporary folder through `panther_engine.treegrafter.parity.data_folder`. On 19, it grafts three of the engine's golden cases, the form's example (`apoe`), a family that can't be placed (`pthr11034`) and a sequence with no hit (`random300`). On 20, on 20's fixture, it grafts 20's same three against 20's goldens: `apoe` at `AN113`, and `pthr11034`, which 20 places, at `PTHR11034:SF18`. It turns each job's hit back into the engine's `TreegrafterHit`, and compares it with the golden through `differences()`, which leaves out the graft point, since EBI's row has none; `apoe`'s, `PTN002498710`, is checked on its own. It also calls `run_treegrafter` with a time limit of a millisecond. It's marked `tools("hmmsearch", "epa-ng")` only: it needs no data folder. The seven took 19 s in the amd64 image, under emulation on an arm64 Mac.

Their tests are marked as the engine's are, `tools("blastp")`, `tools("hmmscan", "hmmsearch")`, `data("csnp")`, `data("refmap")` and `data("hmmscore")` (`tests/markers.py`). A `data` marker names its release, as `data("refmap", panther="20")`; without `panther=`, it reads the release `markers.DATA_RELEASES` names, 19 for refmap and hmmscore, whatever the default:

- **Where `blastp` or a release's data is missing,** they're skipped with the reason, such as `needs the hmmscore data for PANTHER 20`, as natively on Windows and in CI's `api` job. CI's `api-image` job runs the `refmap` data tests and the `hmmscore` and `treegrafter` real jobs in the image on both architectures. On amd64, it also runs the real `csnp` jobs with the image's tools and data, with both set, so a change that breaks the example or a sample protein fails CI. It runs the command below, so it tests the checkout's `api/` and `engine/`, not the packages the image ships.
- **With `PANTHER_REQUIRE_TOOLS=1` and `PANTHER_REQUIRE_DATA=1`,** missing tools or data fail them.
- **EPA-ng counts only at the image's version,** 0.3.8 (`markers.EPA_NG_VERSION`, checked against the engine's lock), as HMMER does.
- **`hmmscan` and `hmmsearch` count only at the image's version,** HMMER 3.4, as in the engine's tests: with another HMMER on `PATH`, such as 3.1b2, which can't read the sample's presses, the hmmscore tests are skipped, naming the version found, or fail where tools are required.
- **The data folder is `PANTHER_DATA_DIR`,** or `.data/` at the repository root.

To run the whole suite with them, with the API image's tools, which has `blastp`, HMMER and uv but not the dev tools: from the repository root, with the cSNP sample, and each release's refmap data and hmmscore sample, in `.data/`:

```sh
docker build --target api -t panther-api .
docker run --rm -v "$PWD/api:/src/api:ro" -v "$PWD/engine:/src/engine:ro" -v "$PWD/.data:/data:ro" \
  -e PANTHER_DATA_DIR=/data -e PANTHER_REQUIRE_TOOLS=1 -e PANTHER_REQUIRE_DATA=1 \
  -e UV_PROJECT_ENVIRONMENT=/tmp/venv -e UV_CACHE_DIR=/tmp/uv-cache -e PYTHONDONTWRITEBYTECODE=1 \
  -w /src/api panther-api sh -c 'uv sync --locked -q && uv run --no-sync pytest -p no:cacheprovider'
```

It installs the dev tools into the container's `/tmp`, and writes nothing to the mounts. The seven real `csnp` jobs took under a minute on CI, `uv sync` included, and about four minutes on a laptop; the `refmap` ones take a few seconds.

In Git Bash, start the `docker run` line with `MSYS_NO_PATHCONV=1`. Otherwise Git Bash rewrites container paths such as `/data` into Windows paths, and every `csnp` job fails with the generic error.

**On Docker Desktop for Windows, the whole suite in the image is impractically slow.** Each app's start checks the data, which stats refmap's 1,534 files and the classification JSON over the bind mount, about 9 s, and the suite starts hundreds of apps. There, run the suite natively, and in the image only the tests that need the tools or data, as CI's `api-image` job does (`wire-hmmscore`, 2026-11-18).
