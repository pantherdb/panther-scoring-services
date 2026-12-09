# Spec Delta

## ADDED Requirements

### Requirement: A job reads its PANTHER release

A `csnp`, `refmap`, `hmmscore` or `treegrafter` job SHALL read the data of the release its input names, or of the service's default release when it names none, and no other release's data. A job of one release MUST NOT fail, or change its answer, because another release's data is missing.

#### Scenario: A cSNP job names its release

- **WHEN** a client submits a `csnp` job with `"panther": "9"` for the form's example, and another without `panther`
- **THEN** both are scored against the PANTHER 9 data with the same result, and each job's `versions.data` is `[{"service": "csnp", "panther": "9", "default": true}]`

#### Scenario: A job for release 19

- **WHEN** a client submits an `hmmscore` job with `"panther": "19"`, where both releases' data are installed
- **THEN** the job is scored against release 19's library, and its `versions.data` is `[{"service": "hmmscore", "panther": "19", "default": false}]`

#### Scenario: A job with no release

- **WHEN** a client submits a `refmap` job with no `panther`
- **THEN** the job maps against release 20's data, and its `versions.data` is `[{"service": "refmap", "panther": "20", "default": true}]`

#### Scenario: One release's data missing

- **WHEN** the API runs with treegrafter's release 20 data and without its release 19 data, and a client submits one `treegrafter` job for each release
- **THEN** the release 19 job fails with the generic 500, and the release 20 job succeeds

#### Scenario: A rejected release

- **WHEN** a client sends `POST /api/v1/jobs` with an `hmmscore` request whose `panther` is `"21"`
- **THEN** the API responds with status 422, one error whose `loc` is `["body", "hmmscore", "input", "panther"]`, and no job is created

### Requirement: Startup check of each PANTHER release

When it starts, the API SHALL check each pinned release of the refmap, hmmscore and treegrafter data on its own, with the engine's data check for that release. For each release that is missing or incomplete, it MUST log one error naming the service and the release, and saying that service's jobs for that release will fail, and MUST still start.

#### Scenario: One release missing

- **WHEN** the API starts with the hmmscore data for release 20 in place and none for release 19
- **THEN** it logs one error saying `hmmscore` jobs for PANTHER 19 will fail, none about hmmscore's release 20, and `GET /api/v1/health` responds with status 200

#### Scenario: Both releases in place

- **WHEN** the API starts and the engine's data check passes for both refmap releases
- **THEN** it logs no error about the refmap data

## MODIFIED Requirements

### Requirement: Job shape

A job SHALL have an `id`, its `service`, a `status` of `queued`, `running`, `succeeded` or `failed`, `created_at`, `started_at` and `finished_at` (UTC timestamps, `null` until reached), a `result`, an `error` and `versions`. The `result` MUST be `null` unless the job succeeded, and the `error` MUST be `null` unless it failed. `versions` MUST be the API, engine and tool versions that the versions report gives, and, of its `data`, only the entry for the release of its own service that the job read, so a result can be traced to the release that made it. A `tools` job reads no data, so its `data` MUST be empty.

#### Scenario: A finished job

- **WHEN** a client polls a `tools` job until its status is `succeeded`
- **THEN** the job has `created_at` ≤ `started_at` ≤ `finished_at`, a non-null `result`, a `null` `error`, and the same `versions` as `GET /api/v1/versions`, except that its `data` is empty

#### Scenario: A job's own data version

- **WHEN** a client polls a `refmap` job submitted with no `panther`, and a `csnp` job
- **THEN** the `refmap` job's `versions.data` is `[{"service": "refmap", "panther": "20", "default": true}]`, and the `csnp` job's is `[{"service": "csnp", "panther": "9", "default": true}]`

#### Scenario: An hmmscore job's data version

- **WHEN** a client polls an `hmmscore` job submitted with `"panther": "19"`
- **THEN** its `versions.data` is `[{"service": "hmmscore", "panther": "19", "default": false}]`

#### Scenario: A treegrafter job's data version

- **WHEN** a client polls a `treegrafter` job submitted with no `panther`
- **THEN** its `versions.data` is `[{"service": "treegrafter", "panther": "20", "default": true}]`

### Requirement: refmap job maps with the engine

A valid `refmap` job request SHALL get status 202 and a job, whose work maps the input's IDs with the engine's refmap mapping, for the input's organism in the input's release. The job MUST succeed with the organism and one mapping per submitted ID, as the engine gives them, in the order submitted, repeated IDs included. An ID with no PANTHER ID is a mapping with a `null` `panther_id`, not a failure.

#### Scenario: The form's example

- **WHEN** a client submits a `refmap` job for `ENDPU` with `"panther": "19"` and the IDs `U1G4Q5`, `U1GCA1`, `U1HRR6`, `U1GLV9`, `U1GJ40` and `U1HQ27`, where release 19's refmap data is available, and polls it until it finishes
- **THEN** the job has status `succeeded`, `organism` `ENDPU`, and the mappings `PTHR11360:SF130`, `PTHR21058:SF0`, `PTHR42765:SF2`, `PTHR28011`, `PTHR13401` and `null`, in that order, as `map_panther.pl` gives them

#### Scenario: Repeated and unknown IDs

- **WHEN** a client submits a `refmap` job for `ENDPU` with `"panther": "19"` and the IDs `U1G4Q5`, `P04217` and `U1G4Q5`
- **THEN** the job succeeds with three mappings: `U1G4Q5` to `PTHR11360:SF130`, `P04217` to `null`, and `U1G4Q5` to `PTHR11360:SF130`

#### Scenario: Release 20 (refmap)

- **WHEN** a client submits a `refmap` job with no `panther`, for an organism and IDs of one of the engine's release 20 goldens, where release 20's refmap data is available
- **THEN** the job succeeds with the mappings of that golden

#### Scenario: The refmap data isn't there

- **WHEN** the API runs without the refmap data and a client submits a valid `refmap` job
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`

#### Scenario: Other jobs still run

- **WHEN** a `refmap` job and a `csnp` job are submitted one after the other
- **THEN** each reaches its own final status, and neither's result holds the other's

### Requirement: hmmscore job scores with the engine

A valid `hmmscore` job request SHALL get status 202 and a job, whose work scores the input's sequence, as `scoring-input` normalised it, with the engine's hmmscore scoring, against the input's release. The job MUST succeed with the engine's hit, unchanged, or with a `null` `hit` when the engine finds none. A sequence that matches no family is a success with no hit, not a failure.

#### Scenario: The hmmscore form's example

- **WHEN** a client submits an `hmmscore` job with `"panther": "19"` for human APOE, the form's example, where `hmmscan`, `hmmsearch` and release 19's hmmscore data sample are available, and polls it until it finishes
- **THEN** the job has status `succeeded` and a hit with `panther_id` `PTHR18976:SF2`, `name` "APOLIPOPROTEIN E", `score` `439.0`, `evalue` `2.2e-133`, and the alignment of the engine's golden for that case

#### Scenario: No hit

- **WHEN** a client submits an `hmmscore` job with `"panther": "19"` for the engine's golden case `no-hit`, where the tools and release 19's data sample are available
- **THEN** the job has status `succeeded` and the result `{"hit": null}`

#### Scenario: Tied best hits

- **WHEN** a client submits an `hmmscore` job with `"panther": "19"` for the consensus of PTHR35774, the engine's golden case `tie-pthr35774`, whose family and subfamily models tie
- **THEN** the job succeeds with the hit `PTHR35774:SF1`, as divergence row 13 gives it

#### Scenario: Release 20 (hmmscore)

- **WHEN** a client submits an `hmmscore` job with no `panther` for human APOE, where the tools and release 20's hmmscore data sample are available
- **THEN** the job succeeds with the hit of the engine's release 20 golden for that case

#### Scenario: The hmmscore data isn't there

- **WHEN** the API runs without the hmmscore data and a client submits a valid `hmmscore` job
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`

#### Scenario: A tool fails

- **WHEN** an `hmmscore` job's search fails because a tool exits with an error whose message names a file path
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`, and the job contains neither the message nor the path

#### Scenario: Other jobs still run beside hmmscore

- **WHEN** an `hmmscore` job and a `csnp` job are submitted one after the other
- **THEN** each reaches its own final status, and neither's result holds the other's

### Requirement: treegrafter job grafts with the engine

A valid `treegrafter` job request SHALL get status 202 and a job, whose work grafts the input's sequence, as `scoring-input` normalised it, with the engine's treegrafter grafting, against the input's release and its active annotation release. The job MUST succeed with the engine's hit and annotation release, unchanged, or with a `null` `hit` when the engine finds none. A sequence that matches no family is a success with no hit, not a failure.

#### Scenario: The TreeGrafter form's example

- **WHEN** a client submits a `treegrafter` job with `"panther": "19"` for human APOE, the form's example, where `hmmsearch`, EPA-ng and the engine's release 19 treegrafter fixture are available, and polls it until it finishes
- **THEN** the job has status `succeeded`, `annotations` `2026-08-28`, and a hit with `panther_id` `PTHR18976:SF2`, `node_id` `AN163`, `graft_point` `PTN002498710`, `protein_class` `PC00052`, `score` `172.6`, `evalue` `5.7e-47`, and the GO terms of the engine's golden for that case

#### Scenario: A family that can't be placed

- **WHEN** a client submits a `treegrafter` job with `"panther": "19"` for the engine's golden case `pthr11034`, where the tools and release 19's fixture are available
- **THEN** the job has status `succeeded` and a hit with `panther_id` `PTHR11034`, a `null` `node_id`, `graft_point` and `protein_class`, and no GO terms

#### Scenario: No treegrafter hit

- **WHEN** a client submits a `treegrafter` job with `"panther": "19"` for the engine's golden case `random300`, where the tools and release 19's fixture are available
- **THEN** the job has status `succeeded`, a `null` `hit`, and the fixture's `annotations`

#### Scenario: Release 20 (treegrafter)

- **WHEN** a client submits a `treegrafter` job with no `panther` for human APOE, where the tools and the engine's release 20 fixture are available
- **THEN** the job succeeds with the hit and annotation release of the engine's release 20 golden for that case

#### Scenario: The treegrafter data isn't there

- **WHEN** the API runs without the treegrafter data and a client submits a valid `treegrafter` job
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`

#### Scenario: A grafting tool fails

- **WHEN** a `treegrafter` job's graft fails because a tool exits with an error whose message names a file path
- **THEN** the job ends with status `failed` and an `error` with status 500 and the generic `detail`, and the job contains neither the message nor the path
