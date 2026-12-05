# Spec Delta

## ADDED Requirements

### Requirement: treegrafter job request

The API SHALL accept a `treegrafter` job request, `{"service": "treegrafter", "input": {"sequence": ...}}`, whose input follows `scoring-input`'s treegrafter rules. An input that breaks one of them, or has a field it doesn't take, MUST get status 422 and the validation problem that `api-service` defines, with the failing field in `loc`, and MUST NOT create a job.

#### Scenario: Two sequences in a treegrafter request

- **WHEN** a client sends `POST /api/v1/jobs` with a `treegrafter` request whose `sequence` is `">one\nMKVQWERTY\n>two\nMKV"`
- **THEN** the API responds with status 422, one error whose `loc` is `["body", "treegrafter", "input", "sequence"]`, no job is created, and the body doesn't contain `MKVQWERTY`

#### Scenario: A field the treegrafter input doesn't take

- **WHEN** a client sends a `treegrafter` request whose `input` also has `"species": "HUMAN"`
- **THEN** the API responds with status 422 and an error whose `loc` names `species`

### Requirement: treegrafter job shape

A `treegrafter` job SHALL have the shape every job has, with `service` `treegrafter` and a `result` that is `null` or `{"hit", "annotations"}`. `annotations` MUST be the date, `YYYY-MM-DD`, of the PAINT annotation release the graft read. `hit` MUST be present, even when `null`, and be `null` when no family passes the cutoff. A hit MUST have the engine's fields, with the same names.

#### Scenario: The treegrafter result in the schema

- **WHEN** a client fetches `/api/v1/openapi.json`
- **THEN** the job union has a `treegrafter` member whose `result` is the treegrafter result or `null`, the result requires `hit` and `annotations`, `hit` is the hit or `null`, and the hit requires `panther_id`, a string; `node_id`, `graft_point` and `protein_class`, each a string or `null`; `go_terms`, a list of strings; `score`, `evalue`, `domain_score` and `domain_evalue`, each a string; and `hmm_from`, `hmm_to`, `ali_from`, `ali_to`, `env_from` and `env_to`, each an integer

### Requirement: A cap on treegrafter jobs running at once

The API SHALL run at most a configured number of `treegrafter` jobs at once, 1 by default, with the rules of hmmscore's cap: a job past it waits `queued` without holding a worker, and counts as waiting toward the cap on waiting jobs. Jobs of other services MUST NOT wait for it; an `hmmscore` job waits only for the cap the two share.

#### Scenario: Two treegrafter jobs with a cap of one

- **WHEN** the API runs with 2 workers and a cap of 1 running `treegrafter` job, and two `treegrafter` jobs start
- **THEN** the second is `queued` while the first runs, and runs once the first finishes

#### Scenario: hmmscore beside a waiting treegrafter job

- **WHEN** the API runs with 3 workers, a cap of 1 running job for each of `treegrafter` and `hmmscore` and a shared cap of 2, one `treegrafter` job is running and a second is waiting for the cap, and a client submits an `hmmscore` job
- **THEN** the `hmmscore` job runs on a free worker while the second `treegrafter` job still waits

#### Scenario: treegrafter jobs waiting for the cap fill the queue

- **WHEN** the API runs with 2 workers, a cap of 1 running `treegrafter` job and a cap of 3 waiting jobs, one `treegrafter` job is running and 3 are waiting for the cap, and a client submits another `treegrafter` job
- **THEN** it is refused with status 503, and no job is created

#### Scenario: A failed treegrafter job frees its place

- **WHEN** a running `treegrafter` job fails, and another is waiting for the cap
- **THEN** the waiting job starts

### Requirement: A cap shared by hmmscore and treegrafter jobs

The API SHALL run at most a configured number of `hmmscore` and `treegrafter` jobs at once, together, 1 by default, besides each service's own cap. A job of either MUST run only when its own cap and the shared cap both have room; otherwise it waits `queued` without holding a worker, and counts as waiting toward the cap on waiting jobs. Jobs of other services MUST NOT wait for it.

#### Scenario: A graft behind an hmmscore job

- **WHEN** the API runs with 2 workers and a shared cap of 1, an `hmmscore` job is running, and a client submits a `treegrafter` job
- **THEN** the `treegrafter` job is `queued` while the `hmmscore` job runs, and runs once it finishes

#### Scenario: Another service beside the shared cap

- **WHEN** the API runs with 2 workers and a shared cap of 1, an `hmmscore` job is running and a `treegrafter` job is waiting for the shared cap, and a client submits a `tools` job
- **THEN** the `tools` job runs on the free worker and reaches `succeeded` while the `treegrafter` job still waits

#### Scenario: A shared cap of two

- **WHEN** the API runs with 3 workers, a shared cap of 2 and a cap of 1 for each service, an `hmmscore` job is running, and a client submits a `treegrafter` job
- **THEN** the `treegrafter` job runs at once

#### Scenario: Jobs waiting for the shared cap fill the queue

- **WHEN** the API runs with 2 workers, a shared cap of 1 and a cap of 2 waiting jobs, an `hmmscore` job is running and 2 `treegrafter` jobs are waiting, and a client submits another `hmmscore` job
- **THEN** it is refused with status 503, and no job is created

#### Scenario: A failed job frees the shared place

- **WHEN** a running `hmmscore` job fails, and a `treegrafter` job is waiting for the shared cap
- **THEN** the `treegrafter` job starts

### Requirement: treegrafter job grafts with the engine

A valid `treegrafter` job request SHALL get status 202 and a job, whose work grafts the input's sequence, as `scoring-input` normalised it, with the engine's treegrafter grafting. The job MUST succeed with the engine's hit and annotation release, unchanged, or with a `null` `hit` when the engine finds none. A sequence that matches no family is a success with no hit, not a failure.

#### Scenario: The TreeGrafter form's example

- **WHEN** a client submits a `treegrafter` job for human APOE, the form's example, where `hmmsearch`, EPA-ng and the engine's treegrafter fixture are available, and polls it until it finishes
- **THEN** the job has status `succeeded`, `annotations` `2026-08-28`, and a hit with `panther_id` `PTHR18976:SF2`, `node_id` `AN163`, `graft_point` `PTN002498710`, `protein_class` `PC00052`, `score` `172.6`, `evalue` `5.7e-47`, and the GO terms of the engine's golden for that case

#### Scenario: A family that can't be placed

- **WHEN** a client submits a `treegrafter` job for the engine's golden case `pthr11034`, where the tools and the fixture are available
- **THEN** the job has status `succeeded` and a hit with `panther_id` `PTHR11034`, a `null` `node_id`, `graft_point` and `protein_class`, and no GO terms

#### Scenario: No treegrafter hit

- **WHEN** a client submits a `treegrafter` job for the engine's golden case `random300`, where the tools and the fixture are available
- **THEN** the job has status `succeeded`, a `null` `hit`, and the fixture's `annotations`

#### Scenario: The treegrafter data isn't there

- **WHEN** the API runs without the treegrafter data and a client submits a valid `treegrafter` job
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`

#### Scenario: A grafting tool fails

- **WHEN** a `treegrafter` job's graft fails because a tool exits with an error whose message names a file path
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`, and the job contains neither the message nor the path

### Requirement: treegrafter job time limit

Each `treegrafter` job's graft SHALL run with its time limit as "treegrafter time limit by length" gives it. The time limit MUST count from when the graft starts, not from when the job was submitted, so a job that waited for a worker or for the running cap has all of it.

#### Scenario: The treegrafter settings reach the graft

- **WHEN** the API starts with `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` and `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` both set to 600, and a `treegrafter` job runs
- **THEN** its graft is given a time limit of 600 seconds

#### Scenario: The default treegrafter time limit

- **WHEN** the API starts with no treegrafter settings in the environment, and a `treegrafter` job runs with 10,000 residues
- **THEN** its graft is given a time limit of 720 seconds

### Requirement: treegrafter time limit by length

A `treegrafter` job's time limit SHALL grow with its residues, by the formula hmmscore's uses, with treegrafter's own settings: the minimum time limit, 300 seconds by default, plus the difference between the time limit, 720 seconds by default, and the minimum, times the residues divided by 10,000, rounded to the nearest second, as divergence row 17 records. It MUST NOT depend on the configured residue limit. The API MUST refuse to start when the minimum is over the time limit.

#### Scenario: APOE's treegrafter time limit

- **WHEN** the API starts with no treegrafter settings in the environment, and a `treegrafter` job runs with APOE's 317 residues
- **THEN** its graft is given a time limit of 313 seconds

#### Scenario: A treegrafter minimum above the time limit

- **WHEN** the API starts with `PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS` set to 800 and `PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS` left at 720
- **THEN** it refuses to start, naming both settings

### Requirement: A treegrafter job past its time limit

A graft that runs past its time limit SHALL be stopped, and the job MUST fail with status 503 and a `detail` that says the graft took longer than the service allows, that the server may be busy, and to try again later or with a shorter sequence. It MUST NOT be reported as an input error. Other jobs MUST be unaffected.

#### Scenario: A graft past its time limit

- **WHEN** a `treegrafter` job's graft runs past its time limit
- **THEN** the job ends with status `failed`, a `null` `result`, and an `error` with status 503 whose `detail` is "The graft took longer than this service allows. The server may be busy: try again later, or with a shorter sequence."

#### Scenario: Other jobs beside a graft past its limit

- **WHEN** one `treegrafter` job runs past its time limit while a `tools` job runs
- **THEN** the `tools` job still ends with status `succeeded`

### Requirement: Startup check of the treegrafter data

When it starts, the API SHALL check the treegrafter data folder with the engine's data check, as it checks the other services' data. If the folder isn't set, or lacks the library, the trees or an active annotation release, the API MUST log an error that says `treegrafter` jobs will fail, with the engine's message, and MUST still start. Missing treegrafter data MUST NOT stop other services' jobs, nor the reverse.

#### Scenario: No treegrafter data

- **WHEN** the API starts with `PANTHER_DATA_DIR` naming a folder that holds the other services' data but no treegrafter data
- **THEN** it logs an error saying `treegrafter` jobs will fail, logs none about the other services' data, and `GET /api/v1/health` responds with status 200

#### Scenario: Complete treegrafter data

- **WHEN** the API starts and the engine's treegrafter data check passes, as it does for the installed fixture
- **THEN** it logs no error about the treegrafter data

## MODIFIED Requirements

### Requirement: A cap on hmmscore jobs running at once

The API SHALL run at most a configured number of `hmmscore` jobs at once, 1 by default. An `hmmscore` job past that number MUST wait with status `queued`, without holding a worker, and run when a running `hmmscore` job finishes. Jobs of other services MUST NOT wait for it; a `treegrafter` job waits only for the cap the two share. A job waiting for the cap MUST count as waiting toward the cap on waiting jobs, and a job that would run at once on a free worker MUST NOT be refused for that cap.

#### Scenario: Two hmmscore jobs with a cap of one

- **WHEN** the API runs with 2 workers and a cap of 1 running `hmmscore` job, and two `hmmscore` jobs start
- **THEN** the second is `queued` while the first runs, and runs once the first finishes

#### Scenario: Another service beside a waiting hmmscore job

- **WHEN** the API runs with 2 workers and a cap of 1 running `hmmscore` job, one `hmmscore` job is running and a second is waiting for the cap, and a client submits a `tools` job
- **THEN** the `tools` job runs on the free worker and reaches `succeeded` while the second `hmmscore` job still waits

#### Scenario: hmmscore jobs waiting for the cap fill the queue

- **WHEN** the API runs with 2 workers, a cap of 1 running `hmmscore` job and a cap of 3 waiting jobs, one `hmmscore` job is running and 3 are waiting for the cap, and a client submits another `hmmscore` job
- **THEN** it is refused with status 503, and no job is created

#### Scenario: Another service beside a full queue of hmmscore jobs

- **WHEN** the API runs with 2 workers, a cap of 1 running `hmmscore` job and a cap of 3 waiting jobs, one `hmmscore` job is running and 3 are waiting for the cap, and a client submits a `tools` job, then a second one while the first is unfinished
- **THEN** the first `tools` job runs on the free worker and reaches `succeeded`, and the second is refused with status 503, since it would wait

#### Scenario: No waiting with a cap of one

- **WHEN** the API runs with 2 workers, a cap of 1 running `hmmscore` job and a cap of 0 waiting jobs, one `hmmscore` job is running, and a client submits a second `hmmscore` job
- **THEN** it is refused with status 503, and a `tools` job submitted next still runs

#### Scenario: A failed hmmscore job frees its place

- **WHEN** a running `hmmscore` job fails, and another is waiting for the cap
- **THEN** the waiting job starts

### Requirement: Job shape

A job SHALL have an `id`, its `service`, a `status` of `queued`, `running`, `succeeded` or `failed`, `created_at`, `started_at` and `finished_at` (UTC timestamps, `null` until reached), a `result`, an `error` and `versions`. The `result` MUST be `null` unless the job succeeded, and the `error` MUST be `null` unless it failed. `versions` MUST be the API, engine and tool versions that the versions report gives, and, of its `data`, only the entry for the job's own service, so a result can be traced to the release that made it. A `tools` job reads no data, so its `data` MUST be empty.

#### Scenario: A finished job

- **WHEN** a client polls a `tools` job until its status is `succeeded`
- **THEN** the job has `created_at` ≤ `started_at` ≤ `finished_at`, a non-null `result`, a `null` `error`, and the same `versions` as `GET /api/v1/versions`, except that its `data` is empty

#### Scenario: A job's own data version

- **WHEN** a client polls a `refmap` job and a `csnp` job
- **THEN** the `refmap` job's `versions.data` is `[{"service": "refmap", "panther": "19"}]`, and the `csnp` job's is `[{"service": "csnp", "panther": "9"}]`

#### Scenario: An hmmscore job's data version

- **WHEN** a client polls an `hmmscore` job
- **THEN** its `versions.data` is `[{"service": "hmmscore", "panther": "19"}]`

#### Scenario: A treegrafter job's data version

- **WHEN** a client polls a `treegrafter` job
- **THEN** its `versions.data` is `[{"service": "treegrafter", "panther": "19"}]`

### Requirement: Configuration from the environment

The API SHALL read the number of worker processes, the job expiry time, the results budget, the cap on waiting jobs, the request body limit, hmmscore's residue limit, job time limit, cap on running jobs and `hmmscan` thread count, treegrafter's residue limit, job time limits and cap on running jobs, and the cap shared by hmmscore and treegrafter jobs from environment variables when it starts, and use defaults when they are unset. An invalid value MUST stop the API from starting instead of being ignored.

#### Scenario: Defaults

- **WHEN** the API starts with no job settings in the environment
- **THEN** it runs jobs with 2 worker processes, keeps finished jobs for 24 hours within a results budget of 256 MiB, lets 50 jobs wait for a worker, accepts request bodies of up to 16 MiB, takes hmmscore and treegrafter sequences of up to 10,000 residues, gives an hmmscore job 720 seconds and a treegrafter job 720 seconds at 10,000 residues, runs 1 hmmscore or treegrafter job at a time, and runs `hmmscan` with `--cpu 0`

#### Scenario: Invalid setting

- **WHEN** the API starts with the worker count set to 0, the cap on waiting jobs set to -1, the body limit set to 0, or the results budget set to 0
- **THEN** the API fails to start

#### Scenario: Invalid hmmscore setting

- **WHEN** the API starts with the hmmscore residue limit set to 0 or to 10,001, the hmmscore time limit set to 0, the cap on running hmmscore jobs set to 0, or the `hmmscan` thread count set to -1
- **THEN** the API fails to start

#### Scenario: Invalid treegrafter setting

- **WHEN** the API starts with the treegrafter residue limit set to 0 or to 10,001, either treegrafter time limit set to 0, the cap on running treegrafter jobs set to 0, or the shared cap set to 0
- **THEN** the API fails to start

### Requirement: The size of a job's input

A job's lines SHALL give the size of its input: for `csnp`, the species code, the sequence's length in residues and the number of substitutions; for `refmap`, the organism code and the number of IDs; for `hmmscore` and `treegrafter`, the sequence's length in residues. They MUST NOT contain the submitted sequence, substitutions or IDs.

#### Scenario: A cSNP job's size

- **WHEN** a `csnp` job for `HUMAN` with a sequence of 347 residues and 3 substitutions finishes
- **THEN** its line has `HUMAN`, 347 residues and 3 substitutions, and neither the sequence nor any substitution

#### Scenario: An hmmscore job's size

- **WHEN** an `hmmscore` job with a sequence of 317 residues finishes
- **THEN** its line has 317 residues, and not the sequence

#### Scenario: A treegrafter job's size

- **WHEN** a `treegrafter` job with a sequence of 317 residues finishes
- **THEN** its line has 317 residues, and not the sequence

### Requirement: A job past its time limit is logged as such

When an `hmmscore` or `treegrafter` job fails past its time limit, its finish line SHALL be a `WARNING` that says so, with the job's residues, its time limit and how long it ran, and no traceback. The line MUST NOT contain the sequence.

#### Scenario: The line

- **WHEN** an `hmmscore` job of 317 residues runs past its time limit of 139 seconds
- **THEN** the log has one `WARNING` finish line for it, naming 317 residues, the limit of 139 s and its run time, with no traceback and no residue of the sequence

#### Scenario: A treegrafter job's line

- **WHEN** a `treegrafter` job of 317 residues runs past its time limit of 313 seconds
- **THEN** the log has one `WARNING` finish line for it, naming 317 residues, the limit of 313 s and its run time, with no traceback and no residue of the sequence
