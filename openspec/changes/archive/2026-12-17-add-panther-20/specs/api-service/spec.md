# Spec Delta

## ADDED Requirements

### Requirement: refmap routes take a PANTHER release

`GET /api/v1/refmap/organisms` and `GET /api/v1/refmap/organisms/{code}/classification` SHALL take an optional query parameter `panther`, naming a release refmap serves, and answer for that release, or for refmap's default release, `"20"`, without it. A value refmap doesn't serve MUST get status 404 and a problem-details body that names the releases it serves and doesn't contain the value.

#### Scenario: Each release's organisms

- **WHEN** a client sends `GET /api/v1/refmap/organisms?panther=19`, then `GET /api/v1/refmap/organisms`
- **THEN** the first lists release 19's organisms, and the second release 20's, each as the engine lists them for that release

#### Scenario: A release refmap doesn't serve

- **WHEN** a client sends `GET /api/v1/refmap/organisms?panther=18`, or `GET /api/v1/refmap/organisms/ENDPU/classification?panther=..%2F19`
- **THEN** the API responds with status 404 and a problem-details body naming the releases `19` and `20`, without the requested value, and builds no path from it

#### Scenario: The release in the schema

- **WHEN** a client fetches `/api/v1/openapi.json`
- **THEN** both routes list an optional query parameter `panther`, whose description names the releases and the default, and neither lists a 422 response

#### Scenario: A classification of release 19

- **WHEN** a client fetches `GET /api/v1/refmap/organisms/ENDPU/classification?panther=19`, with release 19's data and its classification JSON built
- **THEN** the mappings are the engine's `classification_mappings` of ENDPU's release 19 file

## MODIFIED Requirements

### Requirement: Versions report

The API SHALL answer `GET /api/v1/versions` with status 200 and a JSON body giving the API's version, the engine's version, and each external tool the engine uses (`blastp`, `hmmscan`, `hmmsearch`, `epa-ng`) with its version. A tool that is missing, or whose version can't be read, MUST be listed with a `null` version instead of being left out or failing the request. The body MUST also list, for each ported scoring service, every PANTHER release it serves, as the engine reports them, whether or not the data is installed, each with `default` true for the release a request that names none reads, and false otherwise. The body MUST NOT contain file paths.

#### Scenario: All tools present

- **WHEN** a client sends `GET /api/v1/versions` and every external tool is installed
- **THEN** the API responds with status 200 and a body with the API version, the engine version, and the four tools in the order `blastp`, `hmmscan`, `hmmsearch`, `epa-ng`, each with its version as a string

#### Scenario: A tool is missing

- **WHEN** a client sends `GET /api/v1/versions` and `epa-ng` is not installed
- **THEN** the API responds with status 200, lists `epa-ng` with a `null` version, and still lists the other three tools with their versions

#### Scenario: No file paths

- **WHEN** a client sends `GET /api/v1/versions`
- **THEN** the body contains no file system path, including the paths at which the tools were found

#### Scenario: cSNP's data

- **WHEN** a client sends `GET /api/v1/versions`, with or without the cSNP data installed
- **THEN** the body's `data` lists `{"service": "csnp", "panther": "9", "default": true}` first, cSNP's frozen PANTHER 9 data, and a `csnp` job's `versions.data` is that entry alone

#### Scenario: refmap's data

- **WHEN** a client sends `GET /api/v1/versions`, with or without the refmap data installed
- **THEN** the body's `data` lists `{"service": "refmap", "panther": "19", "default": false}` and `{"service": "refmap", "panther": "20", "default": true}` after cSNP's, and a `refmap` job submitted with no `panther` has the `versions.data` `[{"service": "refmap", "panther": "20", "default": true}]`

#### Scenario: hmmscore's data

- **WHEN** a client sends `GET /api/v1/versions`, with or without the hmmscore data installed
- **THEN** the body's `data` lists `{"service": "hmmscore", "panther": "19", "default": false}` and `{"service": "hmmscore", "panther": "20", "default": true}` after refmap's, and an `hmmscore` job submitted with `"panther": "19"` has the `versions.data` `[{"service": "hmmscore", "panther": "19", "default": false}]`

#### Scenario: treegrafter's data

- **WHEN** a client sends `GET /api/v1/versions`, with or without the treegrafter data installed
- **THEN** the body's `data` is `[{"service": "csnp", "panther": "9", "default": true}, {"service": "refmap", "panther": "19", "default": false}, {"service": "refmap", "panther": "20", "default": true}, {"service": "hmmscore", "panther": "19", "default": false}, {"service": "hmmscore", "panther": "20", "default": true}, {"service": "treegrafter", "panther": "19", "default": false}, {"service": "treegrafter", "panther": "20", "default": true}]`: the services in the order they were ported, and each service's releases in ascending order. A `treegrafter` job submitted with no `panther` has the `versions.data` `[{"service": "treegrafter", "panther": "20", "default": true}]`

#### Scenario: One default for each service

- **WHEN** a client sends `GET /api/v1/versions`
- **THEN** each service in `data` has exactly one entry whose `default` is true

### Requirement: refmap organism list

The API SHALL answer `GET /api/v1/refmap/organisms` with status 200 and a JSON array of the organisms a `refmap` request's `organism` may name in the requested release, and no other, in the engine's order. Each entry MUST have its `code`, its `name`, the number of `genes` in its classification file, and how many of them have a PANTHER ID (`genes_with_panther_id`). The list MUST come from the engine, and MUST NOT need the refmap data. A browser MUST be allowed to cache it for an hour.

#### Scenario: The organisms

- **WHEN** a client sends `GET /api/v1/refmap/organisms?panther=19`
- **THEN** the API responds with status 200 and an array of 1,533 entries, among them one whose `code` is `ENDPU` and `name` is `Endocarpon pusillum`, with its gene counts, in the engine's order

#### Scenario: Every listed organism is accepted

- **WHEN** a `refmap` job request for a release names any code from that release's list as its `organism`
- **THEN** the organism check accepts it

#### Scenario: The organism list without the data

- **WHEN** the API runs without the refmap data and a client sends `GET /api/v1/refmap/organisms`, with and without `panther`
- **THEN** the API responds with status 200 and the same lists as with the data

#### Scenario: The organism list cached

- **WHEN** a client sends `GET /api/v1/refmap/organisms`, with or without `panther`
- **THEN** the response has the header `Cache-Control: public, max-age=3600`

#### Scenario: The organism list in the schema

- **WHEN** a client fetches `/api/v1/openapi.json`
- **THEN** the schema lists `GET /api/v1/refmap/organisms`, with a 200 response that is an array of entries, each with a required string `code`, a required string `name`, and required integers `genes` and `genes_with_panther_id`

### Requirement: refmap classification of an unlisted organism

The API MUST check the `code` of `GET /api/v1/refmap/organisms/{code}/classification` against the requested release's organism list before building any path from it, and MUST answer any code not in it with status 404 and a problem-details body.

#### Scenario: An organism refmap doesn't map for

- **WHEN** a client sends `GET /api/v1/refmap/organisms/{code}/classification` with a code that isn't in the list, such as `NOPE1`, `endpu`, `ENDPUX`, `HUMAN` or `%2E%2E`
- **THEN** the API responds with status 404 and a problem-details body saying refmap doesn't map for an organism with that code and naming the organism list, and builds no path from the code

#### Scenario: An organism of another release

- **WHEN** a client asks for the classification of an organism that release 19 lists and release 20 doesn't, once with `?panther=19` and once without `panther`
- **THEN** the first gets the classification, and the second gets status 404, naming release 20

### Requirement: refmap classification without its file

A request for a listed organism's classification whose built file is missing, for the requested release, or with no data folder set, MUST fail with the generic 500, which names no path. The cause MUST be logged at most once in ten minutes. At startup, for each refmap release whose data is in place, the API MUST log an error naming the release and how many of its classification files are missing, and start anyway.

#### Scenario: The organism's file is missing

- **WHEN** a client asks twice for a listed organism whose classification JSON isn't in the data folder
- **THEN** the API responds both times with the generic 500, whose body names neither the organism's file nor its folder, and logs the cause once

#### Scenario: The startup check

- **WHEN** the API starts with the refmap data in place for both releases, release 19's classification JSON built, and none built for release 20
- **THEN** it logs one error, that refmap classifications for PANTHER 20 will fail until the classification JSON is built, naming how many files are missing, logs none about release 19, and health is 200
