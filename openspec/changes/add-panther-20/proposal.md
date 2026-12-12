# Proposal

**Area:** cross-cutting: `engine/` (the release dimension in refmap, hmmscore and treegrafter, and the PANTHER 20 pins, samples, fixture and goldens), `api/` (the request field on all four jobs, the versions report, the refmap routes and the startup checks), `frontend/` (a release choice on three forms and the release on the job page), and their docs, tests and CI. csnp's data and engine are untouched: it stays on its frozen PANTHER 9 data, and its input accepts only `"9"`.

**Depends on:**

- **`add-treegrafter-job`, archived first.** Its spec deltas (the `treegrafter` job, the versions report's treegrafter entry, `Job shape`) aren't in `openspec/specs/` until it is archived, and this change modifies three of them.
- **The PANTHER 20.0 data, published on `data.pantherdb.org`** before each service's pin can be written, for step 3 only (design.md, decisions 8 and 9):
  - hmmscore: `hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz`, published on 2026-12-09;
  - refmap: `generic_mapping/archive/2026-12-15/`, published on 2026-12-10, and linked from the top level on the release day;
  - treegrafter's library: `downloads/TreeGrafter/PANTHER20.0_data.tar.gz`, published on 2026-12-03;
  - treegrafter's PAINT annotations: generated outside this repository, then published under `paint/20.0/<date>/` with a README whose second line is `GO release date: YYYY-MM-DD`. Generated, but it may not be vetted by the release, so treegrafter's 20 may follow the release.

## Why

PANTHER 20.0 is released on 2026-12-15. Its files are on `data.pantherdb.org` before then: TreeGrafter's library, and the hmmscore and refmap data, are there already, and only treegrafter's PAINT annotations are still to come. The engine reads exactly one release per service: `VERSION = "19"` in `hmmscore/data.py`, `treegrafter/data.py` and `refmap/organisms.py`, one `data.json` and one organism list each. So copying `hmmscore/20/` onto the server changes nothing, and no client can ask for a release.

The PANTHER website (`panther-site-java`) will name its release on every call: `"9"` for cSNP, and `"19"`, or `"20"` from the PANTHER 20 site's code, for refmap, hmmscore and treegrafter. Then a change to the API's default never changes what pantherdb.org shows, and the 19 and 20 versions of the site both work on the day of the release. But the live API refuses `panther` on every job today (`extra_forbidden`), so the website can't start until the API accepts it.

So the API serves releases side by side, every job can name one, and 19 stays until the team decides to drop it. **The deadline is refmap's and hmmscore's 20 deployed before PANTHER 20's release on 2026-12-15,** so the PANTHER 20 website can be tested against it and go live on the day. Their default becomes 20 at the release. treegrafter's 20 follows once its PAINT annotations are vetted, which may be after the release.

## What Changes

- **The work ships in four steps** (design.md, decision 9):
  1. The API accepts `panther` on all four job types, with only today's releases, and 19 stays the default. Nothing changes for current callers, and it needs no 20 data.
  2. The PANTHER 19 website starts sending its release, in its own repository.
  3. 20 is added for refmap and hmmscore, with 19 still the default, and deployed before PANTHER 20's release on 2026-12-15. Our scoring site offers 20 from this step. treegrafter's 20 is added once its PAINT annotations are vetted, which may be after the release.
  4. The default flips to 20 at PANTHER 20's release for refmap and hmmscore, and for treegrafter when its 20 is added.
- **A release on every scoring job:** an optional `input.panther`. For `refmap`, `hmmscore` and `treegrafter` it's `"19"` or `"20"`, and left out, the job reads the service's default release: `"19"` until step 4, then `"20"`. For `csnp` it's `"9"`, its only release. The schema lists the allowed values and the default, so clients learn them before a `422`. Any other value is a `422` on `panther`. `tools` inputs don't take it.
- **Each job names the release it read:** its `versions.data` is that release's entry, as today, now with `"default": true` or `false`.
- **The versions report lists every served release:** for each service, one entry per release it serves, in ascending order, each with `default`. **Changed shape:** every data entry gains `default`. For example: `{"service": "hmmscore", "panther": "19", "default": false}, {"service": "hmmscore", "panther": "20", "default": true}`.
- **The refmap routes take a release:** `GET /api/v1/refmap/organisms?panther=19` and `GET /api/v1/refmap/organisms/{code}/classification?panther=19`. Without it, they answer for the default release. A release refmap doesn't serve is a `404`, like an organism it doesn't map for. An organism is checked against the chosen release's list, in a job and in the classification route.
- **The default flips to 20 at PANTHER 20's release (step 4) for every client that names no release,** and treegrafter's when its 20 is added. **This is a behaviour change** for those callers: a request that read 19 reads 20 after that deploy. The website isn't affected, since it names its release on every call. A client that must stay on 19 sends `"panther": "19"`.
- **No setting switches a release on or off.** The API serves each service's `RELEASES`, as the engine lists them. A release is pinned, and proven by its goldens, before it's served: it joins `RELEASES` in the pull request that's deployed with its data (design.md, decision 2). Dropping 19 later is a change that removes it from `RELEASES`, then its pins.
- **Each release's data is checked at startup on its own,** and a missing release fails only its own jobs, with the generic `500`, as a missing service does today.
- **The engine:**
  - one pin file per release instead of one `data.json`, and one organism list per release for refmap;
  - `RELEASES` and `DEFAULT_RELEASE` exported by each of the three services, in place of `DATA_VERSION`, and `PINNED`, the releases with pin files, which every engine command and function takes, served or not;
  - the release passed through scoring, mapping, the data checks and every data command (`--panther`);
  - treegrafter's PAINT releases pinned per PANTHER release, with the URL built from it (`paint/<release>.0/<date>/`), and `current` resolved only among that release's pins;
  - each release's active annotation release kept apart, under `treegrafter/<release>/annotations/`.
- **Each service's releases are listed on their own,** so a later release can reach one service before the others. In step 3, refmap and hmmscore get 20 before the release, and treegrafter once its PAINT annotations are vetted. Each service's default flips to 20 once it serves 20 and PANTHER 20 is released (design.md, decision 9).
- **The frontend:**
  - a release choice on the refmap, HMM scoring and TreeGrafter forms when the service lists more than one release, starting on the default, from the versions report, so the site offers 20 from step 3, before the release;
  - the refmap organism selector lists the chosen release's organisms;
  - "Edit and resubmit" keeps the release;
  - the job page names the release its result came from;
  - the footer lists each service's releases and marks the default.
- **Parity for 20:** goldens for each service, made by its reference on the 20 data, as 19's were: the legacy Perl for hmmscore and refmap, and EBI's command line at the pinned commit for treegrafter. That means a 20 hmmscore data sample and a 20 treegrafter fixture beside 19's.
- **Docs:** the server runbook and a dated deployment record for each step, `docs/testing/` for the release flag, `docs/design/tech-stack.md`'s data table, which says "19 today", and `api/CLAUDE.md`.

## Capabilities

### New Capabilities

None. The release belongs to each service's existing capabilities.

### Modified Capabilities

- `scoring-input`: a new requirement for the optional `panther` field of every scoring input: `"9"` for cSNP, and `"19"` or `"20"` for the others. `tools` doesn't take it. The refmap organism is checked against the chosen release's organisms.
- `scoring-jobs`: a job reads its release and names it, a cSNP job included. The startup check covers each release on its own. `Job shape`'s data entry gains `default`. The refmap, hmmscore and treegrafter scenarios name release 19, whose data they use.
- `api-service`: the versions report lists each service's releases with `default`. The refmap organism list and classification take `?panther=`, with a `404` for a release refmap doesn't serve.
- `scoring-ui`: the release choice on three forms when a service lists more than one release, the release on the job page, and each service's releases in the footer.
- `refmap-data`: pins, layout, fetch, verify, organism list, pinning, CI and the classification JSON, per release.
- `refmap-engine`: mapping, organisms, data check, command line, parity and the whole classification, per release. `PINNED`, `RELEASES` and `DEFAULT_RELEASE`.
- `hmmscore-data`: pins, layout, pinning, fetch and verify per release. A data sample for 20.
- `hmmscore-engine`: scoring, data check, command line and parity per release. `RELEASES` and `DEFAULT_RELEASE` replace `DATA_VERSION`, and `PINNED` lists the releases the engine takes.
- `treegrafter-data`: pins, layout, pinning, fetch, verify, PAINT releases, `current`, the active release and the fixture, per release.
- `treegrafter-engine`: grafting, the annotation release, data check, command line and parity per release. `RELEASES` and `DEFAULT_RELEASE` replace `DATA_VERSION`, and `PINNED` lists the releases the engine takes.

## Parity

No method changes. Each reference is data-agnostic: the legacy `map_panther.pl` and `pantherScore.pl` and EBI's `treegrafter.py` read whatever release they're given. So parity for 20 is proven the way it was for 19: the reference makes goldens on the 20 data, and the engine must match them exactly.

This change needs **no divergence row.** A 20 golden that the engine can't match is a finding, and would need a row with an approver before 20 ships for that service. A different answer from 19 for the same input is not a divergence: it's the new release's data.

## Impact

- **`engine/`:**
  - `refmap/`, `hmmscore/` and `treegrafter/`: `data.py`, `organisms.py`, `scoring.py`, `mapping.py`, `cli.py`, `parity.py` and `__init__.py`;
  - the per-release pin files, which replace each `data.json`, and refmap's per-release organism lists;
  - hmmscore's 20 sample manifest;
  - treegrafter's 20 fixture and goldens, and refmap's and hmmscore's 20 goldens;
  - the tests.
- **`api/`:**
  - `jobs/csnp.py`, `jobs/refmap.py`, `jobs/hmmscore.py`, `jobs/treegrafter.py` and `jobs/fields.py`;
  - `versions.py`, `main.py`, `routers/refmap.py` and `routers/versions.py`;
  - `openapi.json`, and the tests: `refmap_golden.py` and the real-job tests name release 19.
- **`frontend/`:**
  - the three forms, the refmap organism query, `keptInput.ts` and `formFields.ts`;
  - the job page and the footer;
  - the MSW mocks, the generated `schema.d.ts`, and unit and e2e tests.
- **CI:** the refmap data, the hmmscore sample and the treegrafter fixture for both releases. Each cache is keyed on its own manifest, so 20's are downloaded once.
- **The server:**
  - about 67 GB more for hmmscore 20;
  - about 4.4 GB for treegrafter 20's library, and 320 MB for each prepared PAINT release;
  - a few hundred MB for refmap 20 and its classification JSON.

  The data is fetched with the new image's engine before the container is switched, in step 3 (design.md, decision 9).
- **Clients:**
  - The website names its release on every call from step 2, so the default's flip doesn't move it.
  - Any other caller that names no release gets 20 from step 4, or for treegrafter, once its 20 is added.
  - Once the website sends `panther`, the API can't roll back to an image from before step 1, which refuses the field.

## Open Questions

- **The refmap example on 20.** The form's example is six `ENDPU` IDs. Whether ENDPU and those IDs are in 20's classification, and what they map to, is known only once 20 is pinned. The example may need to change.
- **Samples and goldens for 20 (answered on #102, 2026-12-11).** 20 gets an hmmscore data sample and a treegrafter fixture, cut the way 19's were, so CI proves parity for both releases. If refmap's or hmmscore's 20 sample or goldens aren't ready by 2026-12-13, that service's 20 is served on a full-library parity run with no differences, and its sample, goldens and CI follow before its default flips (design.md, decision 7).
- **treegrafter 20's tarball layout (answered by the survey, 2026-12-11).** Only the full `PANTHER20.0_data.tar.gz` is published, not a `_trees_hmms_only` variant. For 19, the full tarball held the same library plus an older annotation file. 20's holds no annotation file: its members are 19's `_trees_hmms_only` layout, so the pin command accepts it, and fetch's skip list is unchanged (task 4.3).
- **The 20 PAINT file.** It's generated, but may not be vetted by the release. Its date, its GO release, and whether every node of 20's trees has an entry, which `prepare` requires, are known once it's vetted and published.
- **The PANTHER 20 website's tree grafting until treegrafter serves 20 (answered on #102, 2026-12-11).** A call naming `"20"` for treegrafter gets a `422` naming 19 until then. The website's developer holds grafting back on the PANTHER 20 site until treegrafter serves 20 (task 7.5).
- **Server disk.** Whether the server has about 72 GB free for 20 beside 19 needs checking before the fetch.
