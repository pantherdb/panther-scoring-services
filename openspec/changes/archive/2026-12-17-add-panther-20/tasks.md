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

- [x] 2.1 `jobs/refmap.py`, `jobs/hmmscore.py` and `jobs/treegrafter.py`:
  - `panther` is a `Literal` of the engine's `RELEASES`, defaulting to `DEFAULT_RELEASE`, so `"19"` alone for now;
  - its message names the releases, through `problems.py`, and never echoes the value;
  - refmap's organism check moves to a model validator after `panther`, with a shape check left on the field (design.md, decision 5).

  Verify in the input tests, with a distinctive invalid value asserted absent from each body (spec: scoring-input, "PANTHER release of a scoring input"; "refmap organism is an organism code", with each of its scenarios). Each failure test sits beside a success test
- [x] 2.2 `jobs/csnp.py`: `panther` is a `Literal` of `(DATA_VERSION,)`, defaulting to it, and `run_csnp()` doesn't pass it on (design.md, decision 3). Verify that `"9"` and no field give the same job, that `"19"` is refused with an error naming 9 and not the value, and that a `tools` input still refuses the field (specs: scoring-input, "cSNP's one release", "cSNP refuses another release", "tools takes no release"; scoring-jobs, "A cSNP job names its release")
- [x] 2.3 `jobs/work.py` and each `run_<service>`:
  - the engine's input gets `panther`, for refmap, hmmscore and treegrafter;
  - `log_summary()` names the release, as in `PANTHER 19, 317 residues`.

  Verify with a stand-in `run_job` that the worker receives the release, and in `tests/test_job_logs.py` that the line names it and still holds no sequence or ID
- [x] 2.4 `versions.py`:
  - `DataVersion.default`;
  - `read_versions()` lists each service's `RELEASES` in ascending order, csnp's `DATA_VERSION` as its one release;
  - `for_job(service, panther)` gives a job its release's entry, and the store uses it.

  Verify in `tests/test_versions.py` and the job tests (specs: api-service, "Versions report"; scoring-jobs, "Job shape", "A job reads its PANTHER release")
- [x] 2.5 `main.py`:
  - the startup check runs per release in `RELEASES`, one line per missing release, naming it;
  - the classification JSON check runs per refmap release whose data is in place.

  Verify with patched checks and two made-up releases that a missing one logs one error naming it and none for the other, and that health is 200 (specs: scoring-jobs, "Startup check of each PANTHER release"; api-service, "refmap classification without its file")
- [x] 2.6 `routers/refmap.py`:
  - `?panther=` on both routes, checked by hand against `RELEASES` before the code and before any path;
  - a `404` naming the releases, without the value;
  - the organism list and the classification file for the release.

  Verify in the route tests, including `..%2F19`, and, with two made-up releases patched in, an organism listed in only one. Also verify that the schema has the parameter on both routes and no `422` on either (spec: api-service, "refmap routes take a PANTHER release")
- [x] 2.7 Tests that use 19's data name `"panther": "19"`: `refmap_golden.py`'s folder and jobs, and the hmmscore and treegrafter real jobs. Then step 4's flip changes no test but the defaults' (design.md, decision 10). Verify that they run, not skip, in the pull request's CI logs, on both architectures
- [x] 2.8 Regenerate `api/openapi.json` with `uv run python -m panther_api.openapi`. Verify that `tests/test_openapi.py` passes. In `git diff --ignore-cr-at-eol api/openapi.json`, check:
  - the csnp input gains an optional `panther` with a `const` of `"9"` and default `"9"`. Pydantic writes a `const`, not an `enum`, for a one-value `Literal`;
  - the refmap, hmmscore and treegrafter inputs gain one with a `const` of `"19"` and default `"19"`;
  - `DataVersion` gains a required `default`;
  - the refmap routes gain `panther`.
- [x] 2.9 Docs:
  - `docs/testing/api.md`: the release in example requests, cSNP's included;
  - `api/README.md`;
  - `api/CLAUDE.md`:
    - "Each job names its own service's data" becomes per release;
    - the startup check is per release;
    - csnp's field is the one exception to the models mirroring the engine's.

  Verify with `npx markdownlint-cli2`
- [x] 2.10 API checks: `uv run ruff check`, `ruff format --check`, `basedpyright` and `pytest` pass natively, and the image's tests pass

## 3. Step 1: the frontend's contract, and the deploy

- [x] 3.1 `npm run api:types` regenerates `src/app/api/schema.d.ts` from 2.8's schema. Verify that CI's `frontend` job finds no difference, and that `npm run type-check` passes
- [x] 3.2 MSW mocks: each versions entry gains `default`. Verify that the dev server in mock mode still works, that the mock-data banner is still shown, and that the footer's unit tests pass unchanged
- [x] 3.3 `docs/deployment/runbook-server.md`'s rollback: once the website sends `panther`, never roll back to an image from before step 1. Verify with `npx markdownlint-cli2`
- [x] 3.4 Deploy step 1 on the server and write its dated deployment record, naming the oldest image that's safe to roll back to. This is the engine developer's. Verify on the server that a csnp job with `"panther": "9"` and an hmmscore job with `"panther": "19"` succeed, and that `"20"` gets a `422` naming 19. Then tell the website's developer that the API accepts `panther`

## 4. Step 3, engine: pin and prove 20

Every task here merges to `main` as it's ready: a pinned release isn't served, so the API doesn't offer 20 until a service's `RELEASES` gains it, in 5.1 or 7.5 (design.md, decision 2).

- [x] 4.0 Pinned isn't served (design.md, decision 2):
  - each service exports `PINNED`, the releases with a committed `pins/<release>.json`, read from its `pins/` folder by `core/release.py`'s `pinned_releases`;
  - `check_release` and `--panther` check `PINNED`, so every engine entry point and command takes a pinned release that isn't served, and refmap's organism lists load for each pinned release;
  - `RELEASES` is what the API offers, `("19",)` for the three services until step 3;
  - the engine's tests that loop over releases for pins, goldens and samples loop over `PINNED`.

  Verify that the engine's tests check that every release in `RELEASES` is pinned, that every pinned release is taken whether or not it's served, and that an unpinned one is refused, naming the pinned ones. Verify that the engine's checks pass and the API's tests pass unchanged (specs: refmap-engine, hmmscore-engine and treegrafter-engine, "Pinned releases"; the data specs, "The release a command acts on")
- [x] 4.1 refmap 20, published under `generic_mapping/archive/2026-12-15/` (design.md, decision 8):
  - `data manifest --panther 20` writes 20's manifest and organism list, which pin 20. `RELEASES` gains it in 5.1;
  - the reference image makes 20's goldens, under `engine/tests/golden/refmap/20/`, from 20's test list if the release has one, and from the hand-made and made-up cases;
  - `parity full --panther 20` reports no differences;
  - check whether ENDPU and the form's six example IDs are in 20, and what they map to, and record it in Notes for 5.6.

  Verify with `pytest`, with both releases' data required (spec: refmap-engine, "Parity with the reference")
- [x] 4.2 hmmscore 20, published at `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`:
  - `data manifest --panther 20` with the tarball's prefix, which pins 20. `RELEASES` gains it in 5.1;
  - build 20's data sample (spec: hmmscore-data, "A data sample for release 20"), publish it as a new release asset with its own manifest, and commit each architecture's `hmmscan` table;
  - the reference image (HMMER 3.1b2) makes 20's goldens on it, under `engine/tests/golden/hmmscore/20/`.

  Verify with `pytest` in the engine image on both architectures, with both samples required. If the sample or goldens aren't ready by 2026-12-13, hmmscore's 20 is served on a parity run of 20's golden set on the full 20 library instead, with no differences, recorded in `docs/parity/`. The sample, goldens and CI then follow before 7.1 (design.md, decision 7)
- [x] 4.3 treegrafter 20's library:
  - it merges to `main` as it's ready: once 20 is pinned, `data fetch`, `verify`, `fixture` and `parity --panther 20` take it, and the API doesn't offer it until 7.5 (design.md, decisions 2 and 9);
  - survey `PANTHER20.0_data.tar.gz` with `data manifest --panther 20`;
  - if it holds an annotation file or other members outside the layout, add them to fetch's skip list, never to the kept files;
  - pin it.

  Verify that `data fetch --panther 20` on a machine with room writes only the layout's files, and checks every one, and that `verify --panther 20` lists nothing missing or differing but `annotations/active`, which needs 20's annotation release; the full `verify --panther 20` is 4.4's (decided 2026-12-11) (spec: treegrafter-data, "Data layout", "Skipped files")
- [x] 4.4 treegrafter 20's PAINT release, once generated:
  - before publishing, run `data manifest --release <date> --panther 20` against the full 20 library with `--readme FILE`, and fix the file until every tree node has an entry;
  - publish it once at `paint/20.0/<date>/` with its README;
  - pin it, and prepare and activate it against the full 20 library;
  - cut 20's fixture;
  - EBI's command line at the pinned commit makes 20's goldens on it, under `engine/tests/golden/treegrafter/20/`;
  - run `parity check --panther 20` on the full 20 library.

  Verify with `pytest`, with `verify --panther 20` passing on the full 20 library once its annotation release is active, and with the parity run's report of no differences (specs: treegrafter-data, "Preparing a release", "Release 20's annotations", "Verifying the data"; treegrafter-engine, "Parity with the reference")
- [x] 4.5 This change's spec deltas: replace the release 20 pin scenarios' placeholders with the real URLs, sizes, sha256s, prefixes, family counts, PAINT date and GO release, as 19's scenarios state them. Do this in refmap-data, hmmscore-data and treegrafter-data. Verify with `npx openspec validate add-panther-20 --strict`
- [x] 4.6 CI:
  - the engine jobs fetch refmap's data and hmmscore's sample for both releases, each cached on its own pin file;
  - treegrafter's fixtures need no download.

  Verify in the pull request's CI logs that no test needing either release's data is skipped, on both architectures (specs: refmap-data, "The refmap data in CI"; hmmscore-data, "The hmmscore sample in CI")
- [x] 4.7 `docs/parity/`: `golden-setup.md` and each service's golden README say how 20's goldens were made, from which pins, and on what date. Verify with `npx markdownlint-cli2`

## 5. Step 3, API and frontend: serve 20

refmap's, hmmscore's and treegrafter's parts go ahead before the release. treegrafter's was to follow once its PAINT file was vetted (7.5), but it was vetted on 2026-12-14, so its part joins this pull request, #108 (5.13; design.md, decision 9).

- [x] 5.1 refmap's and hmmscore's `RELEASES` gain `"20"` in this pull request, the engine's one change in group 5. It's deployed with 20's data (6.3), so no image offers 20 before the server has it (design.md, decision 2). API: 20's real jobs, against 20's sample, fixture and refmap data, and CI's `api-image` job provides both releases. Verify that they run, not skip, in the pull request's CI logs, on both architectures (scoring-jobs, "Release 20 (refmap)", "Release 20 (hmmscore)" and "Release 20 (treegrafter)")
- [x] 5.2 API: regenerate `api/openapi.json`. Verify that `tests/test_openapi.py` passes, and that refmap's and hmmscore's `panther` becomes an `enum` of `"19"` and `"20"` with the default still `"19"`, while treegrafter's stays a `const` of `"19"` until 5.13. Update `docs/testing/api.md` for both releases' data in `.data/`, and run the API checks of 2.10
- [x] 5.3 `npm run api:types` regenerates `schema.d.ts` from 5.2's schema. Verify that CI's `frontend` job finds no difference, and that `npm run typecheck` passes
- [x] 5.4 The footer groups each service's releases and marks the default. Verify with unit tests for one release, two releases, and an answer with no data (spec: scoring-ui, "Versions on every page", "A service with two releases")
- [x] 5.5 The release choice on the refmap, HMM scoring and TreeGrafter forms (design.md, decision 6):
  - shown when the service lists more than one release: newest first, starting on the default;
  - labelled and usable from the keyboard;
  - always sends `panther`, the service's only release when there's no choice;
  - hidden, with no `panther` sent, when the versions report hasn't loaded or failed.

  Verify with unit tests against MSW, one for each scenario of the spec: "PANTHER release on the refmap, HMM scoring and TreeGrafter forms"
- [x] 5.6 refmap's organism query takes the release. The selector keeps an organism the new release lists, and clears one it lacks, with a note. Recheck the example against 4.1's Notes, and if ENDPU or its IDs aren't in 20, propose a new example in this change before changing it. Verify with unit tests (spec: scoring-ui, "The refmap organism selector follows the release")
- [x] 5.7 "Edit and resubmit": `KEPT_FIELDS` and `formFields.ts` gain `panther` for the three services. Verify that a release 19 job reopens with release 19 chosen, and that an input kept without `panther` offers no "Edit and resubmit" (spec scenario: "Edit and resubmit keeps the release")
- [x] 5.8 The job page shows "PANTHER <release>" beside a refmap, hmmscore or treegrafter result, from `versions.data`, and nothing when it's empty. Verify with unit tests (spec: scoring-ui, "The job page names its PANTHER release")
- [x] 5.9 MSW mocks: versions with both releases for the three services, and jobs that echo their request's release. Verify that the dev server in mock mode shows the choice, and that the mock-data banner is still shown
- [x] 5.10 e2e:
  - the refmap, hmmscore and treegrafter specs choose release 19 and check the request and the job page;
  - an `@api` case submits a release 19 hmmscore job against the API image on port 8001, with release 19's sample in `.data/`.

  Verify that they pass on both Playwright projects
- [x] 5.11 Docs:
  - `docs/manual-qa/`: a test case for the release choice on each of the three forms' checklists, and one for the job page's release;
  - `docs/testing/frontend.md`;
  - `frontend/CLAUDE.md`, where it describes the forms.

  Verify with `npx markdownlint-cli2`
- [x] 5.12 Frontend checks: lint, typecheck, Vitest and Playwright pass, as `frontend/CLAUDE.md` lists them
- [x] 5.13 treegrafter's 20 on #108 (decided 2026-12-14), once 4.4 is done, in commits of its own so it can be reverted out if it stalls (design.md, decision 9 and Risks). Its `RELEASES` becomes `("19", "20")`, with `DEFAULT_RELEASE` still `"19"`. API: 20's real jobs against 20's fixture, naming `"20"` (design.md, decision 10), and CI's `api-image` job provides both releases' fixtures. Regenerate `api/openapi.json`, then `npm run api:types`: treegrafter's `panther` becomes an `enum` of `"19"` and `"20"`, default `"19"`. Update `docs/testing/api.md`. Verify that `tests/test_openapi.py` passes, that 20's treegrafter real jobs run, not skip, in the pull request's CI logs on both architectures (scoring-jobs, "Release 20 (treegrafter)"), and that CI's `frontend` job finds no difference

## 6. Step 3: deploy 20 before PANTHER 20's release

- [x] 6.1 `docs/deployment/runbook-server.md`:
  - each service's fetch, verify and classification-JSON commands, with `--panther 19` and `--panther 20`;
  - the disk each release needs;
  - treegrafter 19's fetch with `--annotations 2026-08-28`;
  - step 3's order: fetch and verify 20 with the new image while the old one serves, then switch;
  - the rollback to step 1's image;
  - checking each service's example on each release.

  Verify with `npx markdownlint-cli2`. Also run every new command, as written, against a local data folder with 19's data and 20's samples
- [x] 6.2 Integration: compose with `.data/` holding both releases' refmap data, hmmscore samples and treegrafter fixtures. Submit one job for each service on each release from the site. Each job page names the release, and each result matches that release's golden
- [x] 6.3 On the server, before PANTHER 20's release on 2026-12-15: check the disk, fetch and verify 20 for each service with the new image, build refmap 20's classification JSON, and switch the container. This is the engine developer's. Check the startup log for no missing release, run each service's example on each release, and write the dated deployment record with 20's timings beside 19's. Then tell the website's developer that 20 is ready to test against, for all three services, tree grafting included. If treegrafter's part was reverted out of #108 (5.13), deploy refmap's and hmmscore's without it, and tell the website's developer that treegrafter serves 19 only for now

## 7. Step 4: the default flips to 20 at PANTHER 20's release

- [x] 7.1 The engine's `DEFAULT_RELEASE` becomes `"20"` for refmap and hmmscore, and `DATA_VERSION` goes from both. `tests/conftest.py`'s `refmap_data`, `hmmscore_data` and `DATA_MANIFESTS`, and every engine test that reads refmap's or hmmscore's release 19 data, name 19 instead of the default-release aliases, which would then mean 20. This is the engine developer's. Verify that the engine's tests pass, and that `grep -rn DATA_VERSION api/src engine/src` finds only csnp's, and treegrafter's until 7.5. If 4.2's fallback was used, 7.1 waits for that service's sample, goldens and CI (design.md, decision 7)
- [x] 7.2 Regenerate `api/openapi.json`, then `npm run api:types`. The mocks' default moves to 20. Verify that `tests/test_openapi.py` passes, that refmap's and hmmscore's `enum` defaults to `"20"`, that CI's `frontend` job finds no difference, and that the API's and frontend's checks pass
- [x] 7.3 `docs/design/tech-stack.md`: a dated revision note (`add-panther-20`), and the Shared Concerns data table's "19 today" becomes the releases served and the default. Verify with `npx markdownlint-cli2`
- [x] 7.4 Deploy on the day of PANTHER 20's release, 2026-12-15, and write the dated deployment record with the date the default moved. This is the engine developer's. Verify on the server that refmap's and hmmscore's examples with no `panther` read 20, and with `"panther": "19"` read 19
- [x] 7.5 treegrafter's default flips with refmap's and hmmscore's, in 7.1's pull request and 7.4's deploy (decided 2026-12-14: its 20 is served from 5.13, superseding a separate deploy after the release; design.md, decision 9). Its `DEFAULT_RELEASE` becomes `"20"` and its `DATA_VERSION` goes. Every engine test that reads treegrafter's release 19 data names 19 instead of the default-release aliases, which would then mean 20. 7.2's contract makes treegrafter's `enum` default to `"20"`. Verify on the server that treegrafter's example with no `panther` reads 20, and with `"panther": "19"` reads 19, and that 7.4's deployment record states the date
- [x] 7.6 Final checks from the root: `npx markdownlint-cli2`, `npx openspec validate --all` and `npx openspec validate add-panther-20 --strict`

## Workflow follow-up

- **Review:** the engine, API and frontend developers each approve the artifacts before code is written. The engine developer owns groups 1 and 4, 7.1, the data steps and the server deploys.
- **Publishing the data** is outside this repository: hmmscore's and refmap's 20 data, and treegrafter's 20 PAINT release, on `data.pantherdb.org` (design.md, decision 8).
- **Step 2, the website:** once step 1 is live, `panther-site-java` sends its release on every call, `"9"` for cSNP and `"19"` for the rest, and the PANTHER 20 site sends `"20"`. The PANTHER 20 site holds tree grafting back until treegrafter's 20 is deployed in 6.3 (#102). This is in its own repository.
- **After 7.4's deploy,** archive with `/opsx:archive`. Before that, move into `CLAUDE.md` or `docs/` any lesson that applies beyond this change, such as how to add a PANTHER release.

## Notes

### Next action

**Step 1, groups 2 and 3 (2026-12-11),** is on `feat/add-panther-20-step-1`. 2.1 to 2.10 and 3.1 to 3.3 are done: the API's checks pass natively (`ruff`, `basedpyright`, 803 tests), and the frontend's lint, type check and 627 unit tests. #106's CI passed on `fd67102`, once `ci.yml`'s csnp and hmmscore image checks expected `default: true` in `versions.data` (`de60e69`) and `main` was merged in, with #105. In the API image, on amd64 and arm64, the hmmscore and treegrafter real-job tests ran 4 each and refmap's data tests 2, none skipped but the classification route test, which skips everywhere since CI builds no classification JSON. `test_refmap_jobs.py`, on `refmap_golden.py`'s folder, passed in the `api` job. #106 merged on 2026-12-11, and `panther-api:6944a6e` was deployed on the server the same day. 3.4's checks pass there: a csnp job with `"panther": "9"` and an hmmscore job with `"19"` succeed, and `"20"` gets a `422` naming 19 (`docs/deployment/2026-12-11-server.md`). The startup log has no data warning, the container runs with `--init`, and the ID mapping and TreeGrafter examples succeed through the site, so 3.4 is done. Step 2, the website's, can start, and the website's developer was told on #107 (2026-12-11). Once `panther-site-java` sends `panther`, the API rolls back no further than `6944a6e`. **Next:** step 2, in `panther-site-java`.

Group 1, the engine, is done (2026-12-10): the engine's checks pass natively and in the engine image on arm64 and amd64 (1,752 tests, amd64 under emulation), and the API's 682 tests pass unchanged. #102 merged on 2026-12-11, with the artifacts approved and 0.1 done. Group 2 is the API developer's.

Group 4 is on `feat/add-panther-20-group-4`. 4.1, refmap 20, is done (2026-12-10). 4.0, pinned isn't served, is done (2026-12-11): refmap and hmmscore pin 19 and 20, and serve 19 alone. The engine's 2,228 tests and the API's 682 pass natively; the engine image's run is the pull request's CI.

4.2, hmmscore 20, is done (2026-12-11). `pins/20.json` and `pins/20-sample.json` are written, so 20 is pinned, each architecture's `hmmscan` table and 20's goldens are committed, and the engine's 2,310 tests pass in the engine image on arm64 and amd64 (under emulation) with both samples required. `hmmscore-sample-2` is published as a pre-release (2026-12-11), and a fetch from GitHub into an empty folder matches its manifest. #104's CI passed on `f032599`: the engine image ran 2,320 tests on amd64 and on arm64, none skipped, with data required. Its first run had failed before the upload, on the sample's 404, and on the secret scan: `.gitleaks.toml` allowed refmap's `APICC` and `APIME` checksums only in `refmap/data.json`, the manifest's name before group 1, so its allowlist now names `refmap/pins/<release>.json`.

Pull request #104 merged on 2026-12-11.

**4.3, treegrafter 20's library, is done (2026-12-11).** `PANTHER20.0_data.tar.gz` holds no annotation file: its members are 19's `_trees_hmms_only` layout, and its `PAINT_Annotations_README` says the file was removed from the library download. So `data manifest --panther 20` found no member outside the layout, fetch's skip list is unchanged, and `pins/20.json` pins it: 3,036,908,051 bytes, sha256 `51e8205f…`, 15,790 families, with no annotation release yet. 20 is pinned, and treegrafter's `RELEASES` is still `("19",)`. `data fetch --panther 20 --library` wrote only the layout's files under `treegrafter/20/`: 47,372, the 47,371 in `library.sha256` and the list itself, every line OK in `shasum -c`. Then it stopped at the annotation release, as it must with none pinned for 20: `paint/current/` still holds 19's 2026-08-28 file, and `paint/20.0/` doesn't exist yet. `verify --panther 20` lists only `treegrafter/20/annotations/active` as missing. The engine developer decided on 2026-12-11 to tick 4.3 on the library's checks, and move the full `verify --panther 20` to 4.4, once 20's annotation release is pinned and active. `verify --panther 19` still passes. The engine's 2,229 tests pass natively, and the API's 682. #105's CI passed on `43eaf70`: the engine image ran 2,321 tests on amd64 and on arm64, none skipped. `test_treegrafter_releases.py` now asks only a served release to pin an annotation release, since 20's library is pinned before its first one. The survey is in `docs/parity/treegrafter-library-survey.md`, "Release 20's Library", and `docs/testing/engine.md` names 20's library.

**For 4.4, from the survey.** The fixture's three families are in 20. But no family of 20 has a leaf without an alignment row: the ten that 19 can't place, PTHR11034 among them, have none in 20. So 19's golden case `pthr11034`, "the family alone, with no node", likely grafts to a node on 20, and no family of 20 can show that path. Whether 20's fixture keeps PTHR11034 and its goldens drop or rename that case is the engine developer's call.

Pull request #105 merged on 2026-12-11. That day, `paint/20.0/` was still a 404, and `paint/current/` held 19's 2026-08-28 release. 20's was published at `paint/20.0/2026-12-15/` and vetted on 2026-12-14, and 4.4 is done (below).

Done so far toward later tasks, for treegrafter: 4.5's library scenario ("Release 20's pins"). For refmap and hmmscore: 4.5 (their spec scenarios' values), 4.6 (CI caches and fetches each release's refmap data and hmmscore sample on its own pin file, and #104's logs show no test needing either release's data skipped) and 4.7 (their golden READMEs, `golden-setup.md`, `inputs.md`, and the survey doc's "Release 20's Sample"). Release 20 has no hmmscore `full/` goldens: 4.2 asks only for the sample's. A staging run on 20's full library, as 19's, would make them; whether one is wanted is the engine developer's call.

**`feat/add-panther-20-group-4` can merge to `main` before or after step 1's deploy (3.4).** With 4.0, 20 is pinned but not served: `RELEASES` is `("19",)` for the three services, so step 1's API offers 19 alone, whichever commit its image is built from. 20 is offered from 5.1's pull request, deployed with 20's data in 6.3.

**Step 3, 5.1 to 5.3 (2026-12-14),** is on `feat/add-panther-20-serve-20`. refmap's and hmmscore's `RELEASES` are `("19", "20")`, with `DEFAULT_RELEASE` still `"19"`. treegrafter's stays `("19",)`, so 5.1's treegrafter scenario is 7.5's, with treegrafter's other parts of group 5. The API's source is unchanged, since every check reads the engine's releases:

- **Its tests that expected 19 alone** now expect 19 and 20: `test_release_input.py`, `test_versions.py`, `test_limits.py`'s startup lines, the refmap routes' `404`s and `test_openapi.py`.
- **The `data` marker takes `panther=`,** as the engine's does: `markers.DATA_RELEASES` names 19 for a marker without it.
- **20's real jobs name `"20"`** (design.md, decision 10), so the spec scenarios' "with no `panther`" holds from 7.1 without changing them. For refmap: 20's own test list against its golden, and the form's example on each release, two of whose six IDs map differently on 20. For hmmscore: 20's `apoe`, at 482.9 bits, `no-hit` and `tie-pthr34812`.
- **The contract:** `api/openapi.json` makes refmap's and hmmscore's `panther` an `enum` of 19 and 20, default 19, and keeps treegrafter's a `const` of 19. `schema.d.ts` is regenerated.
- **CI's `api-image` job** fetches both releases' refmap data and hmmscore samples, from the engine jobs' caches, and runs an hmmscore job on 20 against the image.
- **Docs:** `docs/testing/api.md`, `docs/testing/README.md`'s CI table and `api/README.md`.

The checks pass:

- the API's natively: `ruff`, `basedpyright`, and 812 tests passed, 19 skipped;
- the hmmscore real jobs in `panther-api:6944a6e` with this branch's code, 7 passed, amd64 under emulation;
- the refmap data tests natively with both releases, and 20's classification route on all 1,457 organisms once its JSON was built (44 s);
- the engine's natively, 2,229 passed;
- the frontend's type check, lint, format check and 627 unit tests, on Node 25, since Node 20 can't start Vitest.

Pull request #108's CI passed on `c0ab823`, so 5.1 to 5.3 are done. In the API image, on amd64 and arm64:

- the refmap data tests passed 4, 20's two among them, and skipped only the classification route on each release, since CI builds no classification JSON;
- the hmmscore real jobs passed 7, 20's three among them;
- the treegrafter real jobs passed 4;
- an hmmscore job naming `"20"` against the image succeeded with 20's score, 482.9.

The `api` job ran 807 tests, 24 skipped, and the `frontend` job found `schema.d.ts` current.

Until 5.4, our site's footer lists each of refmap's and hmmscore's releases as an entry of its own, with a duplicate React key.

**treegrafter's 20 joins #108 (2026-12-14),** since its PAINT file was vetted (Decisions, 2026-12-14). 20's data for all three services is fetched and verified on the server, with refmap 20's classification JSON built (`docs/deployment/2026-12-14-server.md`). It's on #108 in commits of its own: ffcbe35, the plan; ae68b74, 4.4; and abb9012, 5.13, which can be reverted on its own if #108 stalls.

- **4.4 is done,** by the session that pinned the PAINT release: the pin of release 2026-12-15, 20's fixture of PTHR18976, PTHR11442 and PTHR11034, cut with `data fixture`, 20's goldens, and the engine's treegrafter parity and data tests run over `PINNED`.
  - `pytest`: the engine's suite in `panther-engine:add-panther-20` on arm64, with tools required, 2,346 passed, none skipped; `test_treegrafter_parity.py` and `test_treegrafter_data.py` 99 passed on amd64 and on arm64; natively, 2,253 passed.
  - `parity check --panther 20`: on the fixture, 12 of 12 on amd64 and arm64. On the full library, on arm64, 12 of 12, each byte-identical to its fixture golden, and the 30-protein set 30 of 30. That run took 100 minutes, 52 to 115 s a graft, with a median of 61 s.
  - `verify --panther 20` on the full library: 0 missing and 0 differing, locally and on the server.
  - On 20, four fixture cases answer differently from 19: `apoe` grafts at `AN113`, not `AN163`; `pthr11034` is placed, at `PTHR11034:SF18`, `AN121`; in `apoe-hbb`, APOE's family wins; and `apoe-peptide60` is a hit, at 2.9e-13. 19's goldens still cover the family-alone path and the 1e-8 cutoff's drop, and no family of 20 can show the family-alone path.
- **4.5 and 4.7 are done:** treegrafter-data's "Release 20's annotation release" states the pin, and the treegrafter golden README, `golden-setup.md`, `inputs.md` and the library survey say how 20's goldens were made.
- **5.13 is done.** treegrafter's `RELEASES` is `("19", "20")`, with `DEFAULT_RELEASE` still `"19"`.
  - The API's tests expect 19 and 20 for all three services: `test_release_input.py`, `test_versions.py`, `test_limits.py` and `test_openapi.py`. `test_treegrafter_scoring.py` grafts 20's `apoe`, `pthr11034` and `random300` on 20's fixture, naming `"20"`, against 20's goldens.
  - `api/openapi.json` makes treegrafter's `panther` an `enum` of 19 and 20, default 19, and `schema.d.ts` is regenerated. The API's docs and CI's comment say so; CI's treegrafter step needs no other change, since the tests install each release's committed fixture.
  - Checks: the API's natively, `ruff`, `basedpyright` and 814 passed, 22 skipped; the treegrafter real jobs in `panther-api:6944a6e` with this checkout, amd64 under emulation, 7 passed in 19 s; the frontend's type check and lint; the engine's natively, 2,253 passed.
- **#108's CI passed on abb9012** (run 49405884442), so 5.13 and 4.6 are ticked.
  - `api-image`: the treegrafter real-job tests ran 7 of 7 on amd64 and on arm64, 20's three among them, none skipped, with no data step.
  - `engine-image`: 2,346 passed on each architecture, none skipped, with tools and data required, treegrafter 20's parity and fixture tests among them.
  - `api`: 809 passed, 27 skipped, `test_openapi.py` among them.
  - `frontend`: found `schema.d.ts` current.
  - The only data tests skipped are the two of every organism's refmap classification, as before, since CI doesn't build the classification JSON (`ci.yml`).

Pull request #108 was approved on 2026-12-14, with `main` merged in after #107, and merged that day, as `09eecda`. On #108, the frontend developer suggested that 6.1's runbook land with 6.3's deployment record, and the website's developer asked to hear as soon as 6.3 is done.

**6.3 is done (2026-12-14):** `panther-api:09eecda` is deployed on the server (`docs/deployment/2026-12-14-server.md`).

- In the new image, treegrafter 20's data verifies against the committed pin without `--manifest`: 0 missing and 0 differing. The startup log has no `ERROR` or `WARNING` line.
- Every service's example ran as expected on each release it serves, cSNP on 9: ID mapping; HMM scoring, at 439.0 bits on 19 and 482.9 on 20; and TreeGrafter, at `AN163` on 19 and `AN113` on 20, in 40 s and 41 s. A release no service serves gets a `422`. Through the site, the runbook's Checking It Works passed, on 19, since the site sends no `panther`.
- The website's developer was told on #108 the same day, tree grafting included.

**6.1 is done (2026-12-14),** on #110 with 6.3's record, as the frontend developer suggested.

- `runbook-server.md` gives:
  - each service's fetch, verify and classification-JSON commands, for 19 and for 20, with each release's files;
  - the disk each release needs;
  - treegrafter 19's fetch with `--annotations 2026-08-28`;
  - the container's `docker run`;
  - step 3's order, as "Serving a New PANTHER Release";
  - the rollback to `panther-api:6944a6e` and what it takes away;
  - "Each Release, Through the API", with each release's expected results.
- Run as written, in `panther-api:09eecda` on a Mac:
  - refmap's fetch, `verify` and `build-json` for 19 and 20, from the real downloads into a scratch data folder: 1,533 and 1,457 organisms, with 677 MB and 671 MB in place. The native `build-json` gave the same bytes.
  - treegrafter's `verify` for 19 and 20, against a local data folder with both full libraries: 0 missing and 0 differing.
  - Each Release, Through the API, against a local container: every result as the runbook's table gives it.
- Not run locally: hmmscore's fetch and `verify`, and treegrafter's fetch, which download 18 GB and 3 GB a release. Their 20 forms ran on the server on 2026-12-14 (the record), and their 19 forms are the earlier runbook's with `--panther 19` added.

**6.2 is done (2026-12-14),** on `main` after #108 and #109, with compose's `api` and `web` built from it. `.data/` held both releases' refmap data and hmmscore samples, and TreeGrafter's full libraries for 19 and 20 rather than its fixtures, which give the same answers for APOE. From the site, the ID mapping, HMM scoring and TreeGrafter examples ran on 19 and on 20, six jobs. Each job page named its release, and each result matched that release's golden: `U1GCA1` and `U1GJ40` map differently on 20, APOE scores 439.0 bits on 19 and 482.9 on 20, and grafts at `AN163` on 19 and `AN113` on 20.

**#110 was approved on 2026-12-14** by the frontend developer, with two points out of date once #109 merged, applied on #110. The runbook's Checking It Works now chooses each release on the forms of a site built from `4d5f87e` or later, with 20's results. The Next below updates the site's build before 7.1. The record's "the site needs no rebuild" stays: it was true of #108's deploy.

**Step 4's code, 7.1 to 7.3 and 7.5's (2026-12-15),** is on `feat/add-panther-20-step-4`. That branch was fast-forwarded to the frontend developer's `feat/add-panther-20-step-4-frontend`, whose two commits on `65626d8` (`40ec0a5`, `12bdae5`) are 7.2's frontend part, as they asked on #110. The rest is on top, as `266838b`. 7.5's server checks were 7.4's deploy (below).

- **7.1 and 7.5, the engine:** `DEFAULT_RELEASE` is `"20"` for refmap, hmmscore and treegrafter, and `DATA_VERSION` is gone from all three. `grep -rn DATA_VERSION api/src engine/src` finds only csnp's. Every engine test that reads 19's data, its stand-ins and fixtures included, names 19 (`RELEASE`, `PANTHER`, `--panther 19`, `organism_codes("19")`) rather than a default-release alias. `tests/conftest.py` already named 19, through `DATA_RELEASES`. `hmmscore/library.py`'s `PREFIX` and treegrafter's stay 19's: only pinning and the survey use them.
- **The API's tests:** the defaults' tests (`test_versions.py`, `test_release_input.py`, `test_openapi.py`, the log summaries) expect 20. Those that read 19's organisms or fixture name 19: `test_refmap_organisms.py`, `test_refmap_classification.py`'s data folder, now both releases', and `test_treegrafter_scoring.py`'s fixture, which `parity.data_folder` installed as the default's. `test_release_input.py`'s organism case also checks an input with no `panther` now, as its scenario says.
- **7.2:** `openapi.json` and `schema.d.ts` differ only in the three `enum`s' default, `"20"`, and the descriptions that name it. The frontend developer's commits move the mocks' default to 20 (`versions.ts`, and `organisms.ts`'s default list). The unit tests that sent or showed the default expect 20. refmap's release tests choose 19, and the cleared organism is ACAPH, only in 20. Manual QA's TC 3.4, 3.5, 4.3, 4.4, 5.3 and 5.4 read 20 by default and choose 19. `routeErrors.test.tsx` waits up to 5 s. The same changes made here first matched theirs but for wording, and theirs was kept. On top of theirs: `e2e/refmap.spec.ts` waits for the form before it chooses 19 (Lessons learned), and the commands below name `--panther 19`. CI's hmmscore smoke steps swap: the job with no release expects 20, the default, at 482.9 bits; the other names 19, at 439.0.
- **7.3:** `tech-stack.md`'s revision note; its data table names each release, 20 the default, and the pin files; the hmmscore sample's bullets name both samples' pins.
- **Docs:** `api.md`, `api/README.md`, `frontend.md`, `docs/testing/README.md` and the runbook's footer example. Commands that mean 19's data name `--panther 19`: manual QA's fetches and fixture install, `api.md`'s fixture install (its two lines both installed 20), `frontend.md`'s `@api` specs, and golden-setup's staging runs, full-library run and treegrafter goldens.
- **The checks:**
  - the engine natively: ruff, format, basedpyright, 2,253 passed and 93 skipped (the tools');
  - the engine image, arm64, with the data required: ruff, format, basedpyright, 2,346 passed;
  - the API natively: ruff, format, basedpyright, 814 passed and 22 skipped;
  - the API's real jobs in `panther-api:09eecda` with this branch's `api/` and `engine/` mounted, arm64: csnp's, hmmscore's, treegrafter's and refmap's data tests passed, with one skipped since `.data/` lacks 19's classification JSON;
  - the frontend: type check, lint, format check, 669 unit tests on Node 25, and Playwright in mock mode, 54 passed;
  - `npx markdownlint-cli2`, `npx openspec validate add-panther-20 --strict` and `--all`.
- **Not run:** Playwright in api mode, the engine image on amd64, and CI's `api-image` smoke steps, which run only in CI.

**#111 merged on 2026-12-15** as `e8a3d65`, approved by the frontend developer. Its CI passed on `266838b`, all 13 checks, the engine image on amd64 and the `api-image` smoke steps among them.

- **Playwright in api mode,** the one check it hadn't run, was run by the frontend developer against `panther-api` built from `266838b`, with only 19's data. 63 of 64 specs passed. The 64th, the mobile hmmscore `@api` spec, timed out at 60 s: its job read 19 and succeeded, but waited 36 s behind the desktop project's hmmscore job, then ran 20 s. Rerun alone, the hmmscore specs passed 6 of 6, each on 19.
- **`chooseRelease` still chooses nothing, silently, when called before the form has drawn.** The refmap spec's wait is enough for #111; the frontend developer will make the helper wait for the form in their next frontend pull request.

**7.4 and 7.5 are done (2026-12-15),** recorded in `docs/deployment/2026-12-15-server.md` with the site's build, which came first.

- **The site's build** was updated on the server from `main` at `e8a3d65`, so the refmap, HMM scoring and TreeGrafter forms offer the releases the API serves.
- **`panther-api:e8a3d65` replaced `panther-api:09eecda`,** which is kept as the stopped container `panther-api-09eecda` for rolling back. The default moved to 20 when the container started, at 02:44:21 UTC on 2026-12-16, 18:44 Pacific on 2026-12-15. Its log has no `ERROR` or `WARNING` line.
- **7.4's and 7.5's checks passed** through the site's address:
  - with no `panther`, each job read 20, with `"default": true`: the ID mapping example with `U1GCA1` at `PTHR21058:SF3` and `U1GJ40` at `PTHR13401:SF3`, HMM scoring on APOE at 482.9 bits, and TreeGrafter on APOE at `AN113`, with annotation release 2026-12-15;
  - with `"panther": "19"`, each read 19: `PTHR21058:SF0`, the family `PTHR13401`, 439.0 bits, and `AN163`, with 2026-08-28;
  - refmap lists 1,457 organisms with no release and 1,533 on 19, and `"21"` gets a `422`.
- **The runbook's Checking It Works passed** through the site, with 20 the default on each form and 19 chosen too.
- **TC 3.5, 4.4 and 5.4 didn't run on the server** before the switch, as #109 had asked. Their checks went into Checking It Works on #110, as the frontend developer suggested there, so the record drops them. The three steps it doesn't cover (an organism cleared when the release changes, the arrow keys, and Edit and resubmit keeping the release) were run on 2026-12-17 by the frontend developer, through the built site against `panther-api` built from `e8a3d65`, on desktop and mobile: 10 of 10 passed.
- **Told on 2026-12-15:** the frontend developer on #109, and the website's developer on #108, that 20 is the default for calls that name no release.
- **The record** is on #112, `chore/deploy-site-server`, as #110 was. The frontend developer approved it on 2026-12-17. The website's developer reran the calls both PANTHER sites make against the live API, each naming its release, and got each release's results, cSNP's on 9 included. At their suggestion, the record's and the runbook's rollback rule now say never older than `panther-api:09eecda`, not `6944a6e`.

**Next:**

1. ~~7.6.~~ Done (2026-12-17), below.
2. ~~Move the lessons, then archive.~~ Done (2026-12-17), below.
3. Once step 4 has run long enough not to need it, remove the stopped `panther-api-09eecda`. This is the engine developer's, on the server, and needs no change here.

**7.6 and the archive (2026-12-17),** on `chore/archive-add-panther-20`, after #112 merged as `36bdbcb`.

- **The lessons that apply beyond this change moved out:**
  - root `CLAUDE.md`'s "Adding a PANTHER Release": the four steps, pinned isn't served, surveying a new release's data first, checking each golden case on it, what moves with the default, the frontend reading the releases from `/api/v1/versions`, config that names a pin file's path, and the rollback limit;
  - `frontend/CLAUDE.md`'s End-to-end: a spec that chooses something chooses what isn't the default, and a helper waits for the page it searches;
  - the runbook's "Serving a New PANTHER Release": a trial container proves the image, not the data;
  - `docs/testing/engine.md`: mount data at `/library`, never `/lib`.
  The rest stay here: they're about this change's own steps.
- **`chooseRelease` waits for the form** (`frontend/e2e/release.ts`), the follow-up from #111, so the refmap spec's own wait is gone. On #111's code without that wait, the old helper failed 1 run of 8 and the new one passed 20 of 20.

**Step 3, 5.4 to 5.12, the frontend (2026-12-14),** is on `feat/add-panther-20-step-3-frontend`, with #108 merged in on 2026-12-14. Its first commit is the API developer's docs note after #106 (b7db95e, stranded on step 1's branch after it merged), cherry-picked.

- **5.4:** the footer shows a service's releases as one entry, "PANTHER 19 (default), PANTHER 20", so the duplicate React key is gone.
- **5.5:** `ReleaseField` on the refmap, HMM scoring and TreeGrafter forms, read from the versions report. Each scenario of the spec has a page test against MSW, the keyboard among them.
- **5.6:** the organisms are fetched per release, for `askedRelease`: by no name for the default's. An organism the new release lacks is cleared with a note on the field. The example stays: ENDPU and its six IDs are in 20 (the table below), and `example.ts`'s comment says `U1GJ40` maps to a family in 19 and a subfamily in 20.
- **5.7:** `formFields.ts` has `panther` for the three services.
- **5.8:** the job page says "Results from PANTHER <release>." above the result.
- **5.9:** the mocks serve both releases, and each mocked job names its own.
- **5.10:** the refmap, hmmscore and treegrafter specs choose 19 with `e2e/release.ts`.
- **5.11:** manual QA's TC 3.5, 4.4 and 5.4; `docs/testing/frontend.md`; `frontend/CLAUDE.md`.

The checks pass after the merge:

- `api:types:check` finds `schema.d.ts` current with #108's schema;
- type check, lint and format check;
- 669 unit tests;
- Playwright in mock mode, 54 passed on both projects;
- Playwright in api mode, 64 passed on both projects, against `panther-api` built from this branch on port 8001. That API lists 19 and 20 for the three services, with only 19's data in `.data/`, so the specs' choice of 19 is what lets them pass.

`routeErrors.test.tsx` timed out once in a full run, then passed alone three times and in the next full run: the load timeouts `docs/testing/frontend.md` describes. Pull request #109 merged on 2026-12-14, before 7.1, so the e2e specs name 19 before the default moves.

**For 5.6, refmap 20 and the form's example (2026-12-10).** ENDPU is in 20: 9,228 IDs, as in 19, 7,678 of them mapped. The six IDs on 20, with 19's where it differs:

| ID | 20 | 19 |
| -- | -- | -- |
| `U1G4Q5` | `PTHR11360:SF130` | |
| `U1GCA1` | `PTHR21058:SF3` | `PTHR21058:SF0` |
| `U1HRR6` | `PTHR42765:SF2` | |
| `U1GLV9` | `PTHR28011` | |
| `U1GJ40` | `PTHR13401:SF3` | `PTHR13401`, a family |
| `U1HQ27` | `NOHIT` | |

The example still shows a subfamily, a family and no hit on 20, so it can stay. But `example.ts`'s comment says `U1GJ40` maps to a family, which is true only of 19. The `@api` refmap spec checks 19's six mappings (`docs/testing/frontend.md`), so it must name release 19 (5.10) before the default moves to 20 (7.1).

### Blockers

- None. Step 4 is deployed (2026-12-15).

### Decisions (group 1)

The engine developer agreed on 2026-12-10 to the carve-out for pinning, the order of treegrafter's `RELEASES` in 4.3, and naming 19 in the engine's tests at 7.1 and 7.5. The spec deltas, design.md (decisions 3, 9 and 10) and tasks 4.3, 4.4, 7.1 and 7.5 now say so. The rest is recorded for review on #102.

- **Pin file names** (design.md, decision 3, the engine developer's): `<service>/pins/<release>.json` for each service, `refmap/pins/<release>-organisms.json` and `hmmscore/pins/<release>-sample.json`. The five files moved unchanged with `git mv`.
- **Shared release checks** in `core/release.py`: `check_release` (the releases a service serves; those it pins since 4.0), `release_name` (the shape alone, such as `20`), and `--panther` for the command line.
- **Pinning takes a release that isn't pinned yet.** `data manifest` (each service, treegrafter's `--release` included) and `hmmscore sample build` accept a release that isn't pinned yet, checking only its shape: they're how a release gets pinned. Every other command refuses it. The data specs' "The release a command acts on" says every data command refuses an unpinned release, so it needs that carve-out.
- **treegrafter's order in 4.3 and 4.4.** Superseded on 2026-12-11 by 4.0: the engine's commands take a pinned release that isn't served, so 4.3 and 4.4 merge to `main` as they're ready, and 7.5 adds `"20"` to `RELEASES`. The agreement had been to add it first on a branch never merged before 7.5's deploy, a rule nothing enforced.
- **Default-release aliases.** So the API and every existing test work unchanged, each service keeps the names it had for the default release: `DATA_VERSION`, `MANIFEST`, `FOLDER`, refmap's `ORGANISM_CODES`, `ORGANISM_NAMES`, `ORGANISM_GENES` and `ORGANISMS`, hmmscore's sample `MANIFEST` and `FOLDER`, treegrafter's `PREFIX`. The per-release functions are `organism_codes(panther)` and the like. The API moves to them in group 2. At 7.1 and 7.5, when a default becomes 20, `tests/conftest.py`'s `refmap_data`, `hmmscore_data` and `DATA_MANIFESTS`, and every engine test that reads release 19's data, must name 19 rather than use an alias.
- **Golden and fixture folders per release:** 19's stay where they are; a later release's are `tests/golden/refmap/20/`, `tests/golden/hmmscore/20/parity/`, `tests/golden/treegrafter/20/` and `tests/fixtures/treegrafter/20/`.
- **For 4.2:** hmmscore's `data manifest --prefix` defaults to 19's prefix, so pass 20's tarball's; `hmmscore survey` now takes `--prefix` too. The parity reference's self-check reads each release's expected APOE hit from `SELF_CHECK_HITS` in `hmmscore/parity.py`: `PTHR18976:SF2` at 439.0 bits in 19, 482.9 in 20.
- **hmmscore 20's sample (2026-12-10):** `hmmscore-sample-1`'s 14 families, all in 20, plus PTHR47970, for the example's two other hits on 20's full library, and PTHR34812, 20's smallest one-subfamily family, since PTHR35774 has two subfamilies in 20. The survey doc's "Release 20's Sample" has the table. 20's `names.tab` has no ID without a model file, so `name-without-model` finds nothing in 20.
- **Left for later tasks:** `docs/design/tech-stack.md`'s data table still names `data.json` (7.3). `frontend/src/mocks/data/organisms.ts`'s comment, which named `refmap/organisms.json`, names the pin files since 5.9.

### Decisions (after #102 merged, 2026-12-11)

From the reviews on #102, which merged on 2026-12-11:

- **Pinned isn't served** (the API developer's proposal; design.md, decision 2). The engine takes any release in `PINNED`. `RELEASES` is only what the API offers, and gains a release in the pull request that's deployed with its data. Done in 4.0.
- **Scoring takes a pinned release too.** The proposal kept scoring on `RELEASES`. 4.0 takes `PINNED` everywhere in the engine instead, since the parity commands score through it, and the API's `Literal` alone limits callers to `RELEASES`. Confirm in the reply on #102.
- **The fallback for step 3** (design.md, decision 7). If refmap's or hmmscore's 20 sample or goldens aren't ready by 2026-12-13, that service's 20 is served on a full-library parity run with no differences, and its sample, goldens and CI follow before its default flips. refmap's goldens are done. hmmscore's wait only on publishing its sample.
- **Tree grafting on the PANTHER 20 site** (the website developer, on #102): held back until 7.5.
- **Step 1's date:** the API developer aims for step 1 live on 2026-12-12. The website then needs a few days to send `panther` before 2026-12-15.

### Decisions (groups 2 and 3, 2026-12-11)

- **`panther` isn't a `Literal` built from `RELEASES`** (2.1, 2.2). basedpyright refuses a type built at runtime as an annotation, and the tests patch in two made-up releases, which a `Literal` fixed at import wouldn't see. `jobs/release.py` has two pieces of metadata instead: `release_check`, a `BeforeValidator` that reads the releases on every check, and `release_schema`, which puts into the schema what the `Literal` would have: a `const` for one release, an `enum` for more, the default, and a description. The committed schema is the one decision 5 describes.
- **refmap's organism check is a field validator that reads `panther` from `info.data`,** not a model validator (2.1). `panther` is declared before `organism`, so it's checked first. When it's refused, only the organism's shape is checked, so the input gets one error, on `panther`. The error's `loc` stays `organism`, as a model validator's wouldn't by default.
- **The refmap routes' organism list is cached per release** (`organisms_json(panther)`), and both routes check the release before the code.
- **The frontend's types leave `panther` optional** (3.1). openapi-typescript makes a field that has a default required, so the request types demanded `panther`, though the forms leave it out in step 1 and whenever the versions report hasn't loaded (decision 6). `api:types` now passes `--default-non-nullable false`. `Problem.type` and `ValidationProblem.type` become optional too; nothing reads them.

### Decisions (2026-12-14)

- **treegrafter's 20 joins step 3, on #108** (the engine developer). Its PAINT file was vetted on 2026-12-14: release 2026-12-15 at `paint/20.0/2026-12-15/`, 20,665,689 bytes, sha256 `de7f9021…`, from GO's 2026-08-05 release. So treegrafter's 20 ships with refmap's and hmmscore's in one deploy, with its default 19, and its default flips with theirs (7.5, in 7.1's pull request). This supersedes 7.5's separate deploy after the release (design.md, decision 9). Its part of #108 goes in commits of its own, so it can be reverted out if its CI or review stalls (design.md, Risks).
- **20's fixture keeps PTHR18976, PTHR11442 and PTHR11034** (the engine developer), 19's three families.
- **The deployment record isn't in #108.** It records the deploy of #108's image, so it's finished after #108 merges. It wasn't added to #107 either, which merged on 2026-12-14 without it. It went in a pull request of its own after the deploy (user, 2026-12-14), recording the deploy too. 20's data for all three services was fetched and verified on the server on 2026-12-14 with `panther-api:6944a6e`, treegrafter's with `--manifest` naming this branch's uncommitted pin, since `6944a6e` doesn't pin 20's annotation release.

### Failed approaches

- **Copying hmmscore 19's golden inputs to 20 unchanged (2026-12-10).** Three cases no longer showed what they're for: PTHR35774's tie (two subfamilies in 20), `over-cutoff` (0.001 in 20, on the cutoff) and `best-over-cutoff` (its best model under 1e-3 in 20). 20 has `tie-pthr34812` and new cutoff inputs, from 19's window search run on 20's sample (82 minutes in the arm64 image), checked with 3.1b2 and 3.4 on amd64.
- **Mounting a folder at `/lib` in the engine image** hides the image's own libraries, so every program fails with "no such file or directory". Mount data elsewhere, such as `/library`.

- **Pinning refmap 20 as 19 was (2026-12-10).** `data manifest --panther 20` refused every member: 20's tarball holds its files in `panther_classification/`, where 19's has `panther_classifications/`, and the engine expected the plural. The engine now takes the one folder a tarball's first member names, and refuses any member that isn't that folder or a file directly in it. 19's pins regenerate byte for byte.

### Lessons learned

- **Don't fetch the default release's list again under its own name.** The refmap form asked for the organisms without `?panther=` until the versions report loaded, then again for `?panther=19`. The selector went back to loading, and the extra renders held up the deferred count of a 100,000-ID file to about 5 s, the e2e assertion's limit: it failed about half the time. Fetching the default's for no release keeps the first list (`askedRelease`), and a page test counts the requests.

- **Check for a carve-out when a rule says "every command".** Pinning a new release must accept a value the rule refuses for every other command.
- **Split a concept rather than add a merge rule.** One list meant both "the engine can use it" and "users can choose it", so pinning 20 would have offered it. A rule that a branch mustn't merge before a deploy is enforced by nothing. Two lists, `PINNED` and `RELEASES`, let every branch merge.
- **A new release's data can change its layout without notice.** Survey it with the pin command before anything else: refmap 20's tarball renamed its folder, and hmmscore 20's has another member prefix.
- **When a file moves, look for config that names its path.** Group 1 moved `refmap/data.json` to `pins/19.json`, but `.gitleaks.toml`'s allowlist still named the old path. Nothing failed until a new file at the new path, 20's pin, was scanned.
- **CI checks the API's JSON outside the tests.** `ci.yml`'s `api-image` smoke steps compare a job's `versions.data` with `jq`, so `DataVersion.default` failed them on #106's first run, though every local check passed. `api/CLAUDE.md` now says to check them.
- **A golden case built on particular models must be checked on each release.** Ties and cutoff cases depend on a family's shape and on scores near 1e-3, which a new release moves.
- **A test that chooses the default proves nothing about choosing.** The `@mock` refmap spec chose 19 right after clicking the home page's link, before the form had drawn, and `chooseRelease` returns when it finds no choice to make. While 19 was the default the request still named 19, so the spec passed from 5.10 on. With 20 the default it failed, and it now waits for the form first.
- **A command without `--panther` follows the default.** When the default moved, every doc command that meant 19's data but didn't say so began to act on 20: `api.md`'s two fixture installs both installed 20. Name the release wherever the text depends on it.
- **A trial container's health and versions prove the image, not the data.** On 2026-12-15, the trial container beside the API's mounted a different host folder from the live one, and both answers were still right, since neither reads the data folder. Only the startup log, or a route that reads the data, such as an organism's classification, shows the data is mounted. When a host folder doesn't exist, Docker creates it empty for `-v`, so a mistyped path fails quietly.
- **The oldest image that's safe to roll back to moves up when the website starts calling something new.** It was `6944a6e` while only the PANTHER 19 site called the API, and `09eecda` once the PANTHER 20 site called 20. The record of 2026-12-15 first gave `6944a6e` in its bold rule and `09eecda` only in the sentence after (the website's developer, #112). Put the current limit in the rule itself, and update the runbook's with it.
