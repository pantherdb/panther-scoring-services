# Tasks

The work ships in four steps (design.md, decision 9):

- **Step 1** is groups 1 to 3 and needs no 20 data.
- **Step 2** is the website's, in its own repository (Workflow follow-up).
- **Step 3** is groups 4 to 6, deployed before PANTHER 20's release on 2026-12-15.
- **Step 4** is group 7, at the release.

Groups 1 and 4, task 7.1 and the server deploys (3.4, 6.3, 7.4 and 7.5's) are the engine developer's. Groups 2 and 5's API tasks are the API developer's, and groups 3 and 5's frontend tasks the frontend developer's.

## 0. Before starting

- [x] 0.1 Archive `add-treegrafter-job` (#99), so `openspec/specs/` holds its treegrafter requirements. Verify that `npx openspec validate add-panther-20 --strict` no longer reports that `treegrafter job grafts with the engine` is not found

## 1. Step 1, engine: the release dimension, with 19 the only release

- [x] 1.1 refmap (design.md, decision 3):
  - `data.json` and `organisms.json` become per-release pin files, with only 19 for now;
  - `RELEASES` `("19",)` and `DEFAULT_RELEASE` `"19"`, with `DATA_VERSION` kept as an alias until 7.1, and treegrafter's until 7.5;
  - `RefmapInput.panther`;
  - `panther=` on `check_data`, `classification_mappings`, `classification_json_file` and `check_classification_json`;
  - the organism lists keyed by release;
  - `--panther` on `map`, every `data` command and `parity full`.

  Verify that every existing refmap test passes unchanged against release 19. Also verify that new tests refuse release `"18"` in `map_ids`, `classification_mappings` and `data fetch` before anything is read, and that a command without `--panther` acts on `DEFAULT_RELEASE` (specs: refmap-data, "The release a command acts on"; refmap-engine, "Data releases")
- [x] 1.2 hmmscore: as 1.1, with these differences:
  - `data.json` and `sample.json` become per-release pin files;
  - `HmmscoreInput.panther`, and `panther=` on `check_data`;
  - `--panther` on `score`, every `data` and `sample` command, and the parity commands.

  Verify that every existing hmmscore test, the goldens included, passes against release 19, and that release `"18"` is refused before any tool runs (spec: hmmscore-engine, "Scoring one protein", "An unpinned release")
- [x] 1.3 treegrafter: as 1.1, plus:
  - the PAINT pins move into each PANTHER release's file, and the URL is built as `paint/{release}.0/{date}/`;
  - `current` resolves among the PANTHER release's pins only;
  - each release has its own active annotation release;
  - `TreegrafterInput.panther`, and `panther=` on `check_data` and `annotations`;
  - `--panther` on `score`, every `data` command (`install-fixture` and `fixture` included), and the parity commands.

  Verify that every existing treegrafter test, the goldens included, passes against release 19. Also verify that a test with two made-up PANTHER releases in a temporary folder fetches an annotation release for one and leaves the other's `annotations/active` unchanged (spec: treegrafter-data, "The active release", "Each PANTHER release's own")
- [x] 1.4 `docs/testing/engine.md`:
  - every command gains `--panther` where it means a release;
  - "Pinning a new release" says how a release's pin files are added;
  - treegrafter's 19 fetch names `--annotations 2026-08-28` once `paint/current/` has moved on.

  Verify with `npx markdownlint-cli2` and by running each changed command as written against the 19 data
- [x] 1.5 Engine checks: `uv run ruff check`, `ruff format --check`, `basedpyright` and `pytest` pass, natively and in the engine image on both architectures. The API's tests also pass unchanged, since `DATA_VERSION` is still exported

## 2. Step 1, API: accept the release on every scoring job

- [ ] 2.1 `jobs/refmap.py`, `jobs/hmmscore.py` and `jobs/treegrafter.py`:
  - `panther` is a `Literal` of the engine's `RELEASES`, defaulting to `DEFAULT_RELEASE`, so `"19"` alone for now;
  - its message names the releases, through `problems.py`, and never echoes the value;
  - refmap's organism check moves to a model validator after `panther`, with a shape check left on the field (design.md, decision 5).

  Verify in the input tests, with a distinctive invalid value asserted absent from each body (spec: scoring-input, "PANTHER release of a scoring input"; "refmap organism is an organism code", with each of its scenarios). Each failure test sits beside a success test
- [ ] 2.2 `jobs/csnp.py`: `panther` is a `Literal` of `(DATA_VERSION,)`, defaulting to it, and `run_csnp()` doesn't pass it on (design.md, decision 3). Verify that `"9"` and no field give the same job, that `"19"` is refused with an error naming 9 and not the value, and that a `tools` input still refuses the field (specs: scoring-input, "cSNP's one release", "cSNP refuses another release", "tools takes no release"; scoring-jobs, "A cSNP job names its release")
- [ ] 2.3 `jobs/work.py` and each `run_<service>`:
  - the engine's input gets `panther`, for refmap, hmmscore and treegrafter;
  - `log_summary()` names the release, as in `PANTHER 19, 317 residues`.

  Verify with a stand-in `run_job` that the worker receives the release, and in `tests/test_job_logs.py` that the line names it and still holds no sequence or ID
- [ ] 2.4 `versions.py`:
  - `DataVersion.default`;
  - `read_versions()` lists each service's `RELEASES` in ascending order, csnp's `DATA_VERSION` as its one release;
  - `for_job(service, panther)` gives a job its release's entry, and the store uses it.

  Verify in `tests/test_versions.py` and the job tests (specs: api-service, "Versions report"; scoring-jobs, "Job shape", "A job reads its PANTHER release")
- [ ] 2.5 `main.py`:
  - the startup check runs per release, one line per missing release, naming it;
  - the classification JSON check runs per refmap release whose data is in place.

  Verify with patched checks and two made-up releases that a missing one logs one error naming it and none for the other, and that health is 200 (specs: scoring-jobs, "Startup check of each PANTHER release"; api-service, "refmap classification without its file")
- [ ] 2.6 `routers/refmap.py`:
  - `?panther=` on both routes, checked by hand against `RELEASES` before the code and before any path;
  - a `404` naming the releases, without the value;
  - the organism list and the classification file for the release.

  Verify in the route tests, including `..%2F19`, and, with two made-up releases patched in, an organism listed in only one. Also verify that the schema has the parameter on both routes and no `422` on either (spec: api-service, "refmap routes take a PANTHER release")
- [ ] 2.7 Tests that use 19's data name `"panther": "19"`: `refmap_golden.py`'s folder and jobs, and the hmmscore and treegrafter real jobs. Then step 4's flip changes no test but the defaults' (design.md, decision 10). Verify that they run, not skip, in the pull request's CI logs, on both architectures
- [ ] 2.8 Regenerate `api/openapi.json` with `uv run python -m panther_api.openapi`. Verify that `tests/test_openapi.py` passes. In `git diff --ignore-cr-at-eol api/openapi.json`, check:
  - the csnp input gains an optional `panther` with a `const` of `"9"` and default `"9"`. Pydantic writes a `const`, not an `enum`, for a one-value `Literal`;
  - the refmap, hmmscore and treegrafter inputs gain one with a `const` of `"19"` and default `"19"`;
  - `DataVersion` gains a required `default`;
  - the refmap routes gain `panther`.
- [ ] 2.9 Docs:
  - `docs/testing/api.md`: the release in example requests, cSNP's included;
  - `api/README.md`;
  - `api/CLAUDE.md`:
    - "Each job names its own service's data" becomes per release;
    - the startup check is per release;
    - csnp's field is the one exception to the models mirroring the engine's.

  Verify with `npx markdownlint-cli2`
- [ ] 2.10 API checks: `uv run ruff check`, `ruff format --check`, `basedpyright` and `pytest` pass natively, and the image's tests pass

## 3. Step 1: the frontend's contract, and the deploy

- [ ] 3.1 `npm run api:types` regenerates `src/app/api/schema.d.ts` from 2.8's schema. Verify that CI's `frontend` job finds no difference, and that `npm run typecheck` passes
- [ ] 3.2 MSW mocks: each versions entry gains `default`. Verify that the dev server in mock mode still works, that the mock-data banner is still shown, and that the footer's unit tests pass unchanged
- [ ] 3.3 `docs/deployment/runbook-server.md`'s rollback: once the website sends `panther`, never roll back to an image from before step 1. Verify with `npx markdownlint-cli2`
- [ ] 3.4 Deploy step 1 on the server and write its dated deployment record, naming the oldest image that's safe to roll back to. This is the engine developer's. Verify on the server that a csnp job with `"panther": "9"` and an hmmscore job with `"panther": "19"` succeed, and that `"20"` gets a `422` naming 19. Then tell the website's developer that the API accepts `panther`

## 4. Step 3, engine: pin and prove 20

- [ ] 4.1 refmap 20, published under `generic_mapping/archive/2026-12-15/` (design.md, decision 8):
  - `data manifest --panther 20` writes 20's manifest and organism list, and `RELEASES` gains `"20"`;
  - the reference image makes 20's goldens, under `engine/tests/golden/refmap/20/`, from 20's test list if the release has one, and from the hand-made and made-up cases;
  - `parity full --panther 20` reports no differences;
  - check whether ENDPU and the form's six example IDs are in 20, and what they map to, and record it in Notes for 5.6.

  Verify with `pytest`, with both releases' data required (spec: refmap-engine, "Parity with the reference")
- [ ] 4.2 hmmscore 20, published at `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`:
  - `data manifest --panther 20` with the tarball's prefix, and `RELEASES` gains `"20"`;
  - build 20's data sample (spec: hmmscore-data, "A data sample for release 20"), publish it as a new release asset with its own manifest, and commit each architecture's `hmmscan` table;
  - the reference image (HMMER 3.1b2) makes 20's goldens on it, under `engine/tests/golden/hmmscore/20/`.

  Verify with `pytest` in the engine image on both architectures, with both samples required
- [ ] 4.3 treegrafter 20's library:
  - on the branch that ships 7.5, `RELEASES` gains `"20"` first, so `data fetch`, `verify`, `fixture` and `parity --panther 20` accept it. Never merge that branch before 7.5's deploy, or step 3 would serve treegrafter's 20 (design.md, decision 9);
  - survey `PANTHER20.0_data.tar.gz` with `data manifest --panther 20`;
  - if it holds an annotation file or other members outside the layout, add them to fetch's skip list, never to the kept files;
  - pin it.

  Verify that `data fetch --panther 20` on a machine with room writes only the layout's files, and that `verify --panther 20` passes (spec: treegrafter-data, "Data layout", "Skipped files")
- [ ] 4.4 treegrafter 20's PAINT release, once generated:
  - before publishing, run `data manifest --release <date> --panther 20` against the full 20 library with `--readme FILE`, and fix the file until every tree node has an entry;
  - publish it once at `paint/20.0/<date>/` with its README;
  - pin it, and prepare and activate it against the full 20 library;
  - cut 20's fixture;
  - EBI's command line at the pinned commit makes 20's goldens on it, under `engine/tests/golden/treegrafter/20/`;
  - run `parity check --panther 20` on the full 20 library.

  Verify with `pytest`, and with the parity run's report of no differences (specs: treegrafter-data, "Preparing a release", "Release 20's annotations"; treegrafter-engine, "Parity with the reference")
- [ ] 4.5 This change's spec deltas: replace the release 20 pin scenarios' placeholders with the real URLs, sizes, sha256s, prefixes, family counts, PAINT date and GO release, as 19's scenarios state them. Do this in refmap-data, hmmscore-data and treegrafter-data. Verify with `npx openspec validate add-panther-20 --strict`
- [ ] 4.6 CI:
  - the engine jobs fetch refmap's data and hmmscore's sample for both releases, each cached on its own pin file;
  - treegrafter's fixtures need no download.

  Verify in the pull request's CI logs that no test needing either release's data is skipped, on both architectures (specs: refmap-data, "The refmap data in CI"; hmmscore-data, "The hmmscore sample in CI")
- [ ] 4.7 `docs/parity/`: `golden-setup.md` and each service's golden README say how 20's goldens were made, from which pins, and on what date. Verify with `npx markdownlint-cli2`

## 5. Step 3, API and frontend: serve 20

refmap's and hmmscore's parts go ahead before the release. treegrafter's follow once 4.3 and 4.4 are done, which may be after the release, since its PAINT file may not be vetted by then (design.md, decision 9, and 7.5).

- [ ] 5.1 API: 20's real jobs, against 20's sample, fixture and refmap data, and CI's `api-image` job provides both releases. Verify that they run, not skip, in the pull request's CI logs, on both architectures (scoring-jobs, "Release 20 (refmap)", "Release 20 (hmmscore)" and "Release 20 (treegrafter)")
- [ ] 5.2 API: regenerate `api/openapi.json`. Verify that `tests/test_openapi.py` passes, and that refmap's and hmmscore's `panther` becomes an `enum` of `"19"` and `"20"` with the default still `"19"`, while treegrafter's stays a `const` of `"19"` until 7.5. Update `docs/testing/api.md` for both releases' data in `.data/`, and run the API checks of 2.10
- [ ] 5.3 `npm run api:types` regenerates `schema.d.ts` from 5.2's schema. Verify that CI's `frontend` job finds no difference, and that `npm run typecheck` passes
- [ ] 5.4 The footer groups each service's releases and marks the default. Verify with unit tests for one release, two releases, and an answer with no data (spec: scoring-ui, "Versions on every page", "A service with two releases")
- [ ] 5.5 The release choice on the refmap, HMM scoring and TreeGrafter forms (design.md, decision 6):
  - shown when the service lists more than one release: newest first, starting on the default;
  - labelled and usable from the keyboard;
  - always sends `panther`, the service's only release when there's no choice;
  - hidden, with no `panther` sent, when the versions report hasn't loaded or failed.

  Verify with unit tests against MSW, one for each scenario of the spec: "PANTHER release on the refmap, HMM scoring and TreeGrafter forms"
- [ ] 5.6 refmap's organism query takes the release. The selector keeps an organism the new release lists, and clears one it lacks, with a note. Recheck the example against 4.1's Notes, and if ENDPU or its IDs aren't in 20, propose a new example in this change before changing it. Verify with unit tests (spec: scoring-ui, "The refmap organism selector follows the release")
- [ ] 5.7 "Edit and resubmit": `KEPT_FIELDS` and `formFields.ts` gain `panther` for the three services. Verify that a release 19 job reopens with release 19 chosen, and that an input kept without `panther` offers no "Edit and resubmit" (spec scenario: "Edit and resubmit keeps the release")
- [ ] 5.8 The job page shows "PANTHER <release>" beside a refmap, hmmscore or treegrafter result, from `versions.data`, and nothing when it's empty. Verify with unit tests (spec: scoring-ui, "The job page names its PANTHER release")
- [ ] 5.9 MSW mocks: versions with both releases for the three services, and jobs that echo their request's release. Verify that the dev server in mock mode shows the choice, and that the mock-data banner is still shown
- [ ] 5.10 e2e:
  - the refmap, hmmscore and treegrafter specs choose release 19 and check the request and the job page;
  - an `@api` case submits a release 19 hmmscore job against the API image on port 8001, with release 19's sample in `.data/`.

  Verify that they pass on both Playwright projects
- [ ] 5.11 Docs:
  - `docs/manual-qa/`: a test case for the release choice on each of the three forms' checklists, and one for the job page's release;
  - `docs/testing/frontend.md`;
  - `frontend/CLAUDE.md`, where it describes the forms.

  Verify with `npx markdownlint-cli2`
- [ ] 5.12 Frontend checks: lint, typecheck, Vitest and Playwright pass, as `frontend/CLAUDE.md` lists them

## 6. Step 3: deploy 20 before PANTHER 20's release

- [ ] 6.1 `docs/deployment/runbook-server.md`:
  - each service's fetch, verify and classification-JSON commands, with `--panther 19` and `--panther 20`;
  - the disk each release needs;
  - treegrafter 19's fetch with `--annotations 2026-08-28`;
  - step 3's order: fetch and verify 20 with the new image while the old one serves, then switch;
  - the rollback to step 1's image;
  - checking each service's example on each release.

  Verify with `npx markdownlint-cli2`. Also run every new command, as written, against a local data folder with 19's data and 20's samples
- [ ] 6.2 Integration: compose with `.data/` holding both releases' refmap data, hmmscore samples and treegrafter fixtures. Submit one job for each service on each release from the site. Each job page names the release, and each result matches that release's golden
- [ ] 6.3 On the server, before PANTHER 20's release on 2026-12-15: check the disk, fetch and verify 20 for each service with the new image, build refmap 20's classification JSON, and switch the container. This is the engine developer's. Check the startup log for no missing release, run each service's example on each release, and write the dated deployment record with 20's timings beside 19's. Then tell the website's developer that 20 is ready to test against. If treegrafter's 20 isn't ready, deploy refmap's and hmmscore's without it, and tell the website's developer that treegrafter serves 19 only until 7.5

## 7. Step 4: the default flips to 20 at PANTHER 20's release

- [ ] 7.1 The engine's `DEFAULT_RELEASE` becomes `"20"` for refmap and hmmscore, and `DATA_VERSION` goes from both. `tests/conftest.py`'s `refmap_data`, `hmmscore_data` and `DATA_MANIFESTS`, and every engine test that reads refmap's or hmmscore's release 19 data, name 19 instead of the default-release aliases, which would then mean 20. This is the engine developer's. Verify that the engine's tests pass, and that `grep -rn DATA_VERSION api/src engine/src` finds only csnp's, and treegrafter's until 7.5
- [ ] 7.2 Regenerate `api/openapi.json`, then `npm run api:types`. The mocks' default moves to 20. Verify that `tests/test_openapi.py` passes, that refmap's and hmmscore's `enum` defaults to `"20"`, that CI's `frontend` job finds no difference, and that the API's and frontend's checks pass
- [ ] 7.3 `docs/design/tech-stack.md`: a dated revision note (`add-panther-20`), and the Shared Concerns data table's "19 today" becomes the releases served and the default. Verify with `npx markdownlint-cli2`
- [ ] 7.4 Deploy on the day of PANTHER 20's release, 2026-12-15, and write the dated deployment record with the date the default moved. This is the engine developer's. Verify on the server that refmap's and hmmscore's examples with no `panther` read 20, and with `"panther": "19"` read 19
- [ ] 7.5 treegrafter's 20, once its PAINT file is vetted, which may be after the release: 4.3, 4.4 and treegrafter's parts of groups 5 and 6, with its `DEFAULT_RELEASE` `"20"` and its `DATA_VERSION` gone, in one deploy, which is the engine developer's (design.md, decision 9). Every engine test that reads treegrafter's release 19 data names 19 instead of the default-release aliases, which would then mean 20. Regenerate the contract and types as in 7.2: treegrafter's `panther` becomes an `enum` of `"19"` and `"20"`, with the default `"20"`. Verify on the server that treegrafter's example with no `panther` reads 20, and with `"panther": "19"` reads 19, that the deployment record states the date, and then tell the website's developer that treegrafter serves 20
- [ ] 7.6 Final checks from the root: `npx markdownlint-cli2`, `npx openspec validate --all` and `npx openspec validate add-panther-20 --strict`

## Workflow follow-up

- **Review:** the engine, API and frontend developers each approve the artifacts before code is written. The engine developer owns groups 1 and 4, 7.1, the data steps and the server deploys.
- **Publishing the data** is outside this repository: hmmscore's and refmap's 20 data, and treegrafter's 20 PAINT release, on `data.pantherdb.org` (design.md, decision 8).
- **Step 2, the website:** once step 1 is live, `panther-site-java` sends its release on every call, `"9"` for cSNP and `"19"` for the rest, and the PANTHER 20 site sends `"20"`, for treegrafter only once 7.5 is deployed. This is in its own repository.
- **After 7.5's deploy,** archive with `/opsx:archive`. Before that, move into `CLAUDE.md` or `docs/` any lesson that applies beyond this change, such as how to add a PANTHER release.

## Notes

### Next action

Group 1, the engine, is done (2026-12-10): the engine's checks pass natively and in the engine image on arm64 and amd64 (1,752 tests, amd64 under emulation), and the API's 682 tests pass unchanged. The API and frontend owners approved the artifacts on #102 (2026-12-10, as of bcecdf8), and #99 merged on 2026-12-10 and is merged into this branch, so 0.1 is done. Next: group 2. The artifact updates from group 1's decisions are in (2026-12-10).

### Blockers

- **Step 2** waits on step 1's deploy (3.4).
- **Group 4:** hmmscore's and refmap's 20 data are published (2026-12-09 and 2026-12-10), so 4.1 and 4.2 can start once step 1's engine work is in. 4.4 waits on treegrafter's PAINT file, which is generated outside this repository, but may not be vetted by the release.
- **Step 4 (7.1 to 7.4)** waits on PANTHER 20's release on 2026-12-15, and on step 3 for refmap and hmmscore. It can slip past that day without affecting the website (design.md, Risks).
- **7.5, treegrafter's 20,** waits on its PAINT file being vetted and published.

### Decisions (group 1)

The engine developer agreed on 2026-12-10 to the carve-out for pinning, the order of treegrafter's `RELEASES` in 4.3, and naming 19 in the engine's tests at 7.1 and 7.5. The spec deltas, design.md (decisions 3, 9 and 10) and tasks 4.3, 4.4, 7.1 and 7.5 now say so. The rest is recorded for review on #102.

- **Pin file names** (design.md, decision 3, the engine developer's): `<service>/pins/<release>.json` for each service, `refmap/pins/<release>-organisms.json` and `hmmscore/pins/<release>-sample.json`. The five files moved unchanged with `git mv`.
- **Shared release checks** in `core/release.py`: `check_release` (the releases a service serves), `release_name` (the shape alone, such as `20`), and `--panther` for the command line.
- **Pinning takes an unserved release.** `data manifest` (each service, treegrafter's `--release` included) and `hmmscore sample build` accept a release that isn't in `RELEASES` yet, checking only its shape: they're how a release gets pinned. Every other command refuses it. The data specs' "The release a command acts on" says every data command refuses an unpinned release, so it needs that carve-out.
- **treegrafter's order in 4.3 and 4.4.** `data fetch`, `verify`, `fixture` and `parity --panther 20` refuse 20 until it's in `RELEASES`, which 4.4 adds last. Agreed: add `"20"` to treegrafter's `RELEASES` first, on the branch that ships 7.5, and never merge it before 7.5's deploy, or step 3 would serve treegrafter's 20.
- **Default-release aliases.** So the API and every existing test work unchanged, each service keeps the names it had for the default release: `DATA_VERSION`, `MANIFEST`, `FOLDER`, refmap's `ORGANISM_CODES`, `ORGANISM_NAMES`, `ORGANISM_GENES` and `ORGANISMS`, hmmscore's sample `MANIFEST` and `FOLDER`, treegrafter's `PREFIX`. The per-release functions are `organism_codes(panther)` and the like. The API moves to them in group 2. At 7.1 and 7.5, when a default becomes 20, `tests/conftest.py`'s `refmap_data`, `hmmscore_data` and `DATA_MANIFESTS`, and every engine test that reads release 19's data, must name 19 rather than use an alias.
- **Golden and fixture folders per release:** 19's stay where they are; a later release's are `tests/golden/refmap/20/`, `tests/golden/hmmscore/20/parity/`, `tests/golden/treegrafter/20/` and `tests/fixtures/treegrafter/20/`.
- **For 4.2:** hmmscore's `data manifest --prefix` defaults to 19's prefix, so pass 20's tarball's. The parity reference's self-check expects 19's APOE hit (`PTHR18976:SF2`, 439.0), so 20 needs its own expected hit before `parity reference --panther 20`.
- **Left for later tasks:** `docs/design/tech-stack.md`'s data table still names `data.json` (7.3). `frontend/src/mocks/data/organisms.ts`'s comment names `refmap/organisms.json` (group 3 or 5, the frontend's).

### Failed approaches

None yet.

### Lessons learned

- **Check for a carve-out when a rule says "every command".** Pinning a new release must accept a value the rule refuses for every other command.
