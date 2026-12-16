# Frontend Tests

How to run the frontend's checks, unit and component tests, and end-to-end tests. Run every command from `frontend/`. The conventions for writing tests are in [frontend/CLAUDE.md](../../frontend/CLAUDE.md).

## Setup

Node `^22.22.2` or `>=24.15.0`.

```sh
npm ci                                 # install exactly what package-lock.json lists
npx playwright install chromium        # once per machine, for the e2e tests
```

## Before Claiming Anything Works

```sh
npm run type-check && npm run lint && npm test
npm run test:e2e
```

## Scripts

| Script | What it does |
| ------ | ------------ |
| `npm run dev` | Dev server on port 5173, with the API mocked by MSW |
| `npm run dev:api` | Dev server on port 5173, with `/api` sent to the real API (see [Modes](#modes)) |
| `npm run build` | Type-check, then a production build in `dist/`. MSW is not included |
| `npm run build:e2e` | A production build with MSW turned on, used by mock-mode e2e tests |
| `npm run preview` | Serves `dist/` on port 4173, with `/api` sent to the real API |
| `npm run type-check` | TypeScript over `src/`, `tests/`, `e2e/` and the config files |
| `npm run lint` | ESLint |
| `npm run format` / `format:check` | Prettier: rewrite files, or only report |
| `npm test` | Vitest, once |
| `npm run test:watch` | Vitest, re-running on change |
| `npm run test:e2e` | Playwright in mock mode |
| `npm run test:e2e:api` | Playwright in api mode |
| `npm run test:e2e:site` | Playwright in site mode |
| `npm run api:types` | Generates `src/app/api/schema.d.ts` from `../api/openapi.json` (see [API Types](#api-types)) |
| `npm run api:types:check` | Fails if `src/app/api/schema.d.ts` isn't what `api:types` would generate. Changes no file |

## API Types

The API's types are generated from the committed schema, `api/openapi.json`, with `openapi-typescript`. The API doesn't need to be running.

```sh
npm run api:types          # regenerate src/app/api/schema.d.ts
npm run api:types:check    # check it's current, as CI does
```

- **Run `api:types` whenever `api/openapi.json` changes,** including in the API's own pull request, and commit `schema.d.ts` with it. CI's `frontend` job runs on any change to `api/openapi.json`, and `api:types:check` fails it until the types are regenerated.
- **A renamed or removed field then fails `npm run type-check`** where the frontend uses it, instead of failing in the browser.
- **Never edit `schema.d.ts` by hand.** Name a schema type with an alias, such as `type Versions = components['schemas']['Versions']`.
- **Prettier and ESLint skip it.** The check compares the generator's exact output, so reformatting it would fail the check.

## Unit and Component Tests (Vitest)

Tests live in `tests/`, mirroring `src/`. Vitest collects only `tests/**/*.test.{ts,tsx}`; a test file under `src/` doesn't run.

- **No test data is needed.** API calls are answered by the MSW handlers in `src/mocks/handlers.ts`. A call with no handler fails the test.
- **To change a response in one test**, use `server.use(...)` from `tests/mocks/server.ts`. It's reset after each test.
- **Mocked jobs move forward one status per poll.** `POST /api/v1/jobs` creates a `queued` job of the requested service, `tools`, `csnp`, `refmap`, `hmmscore` or `treegrafter`; each `GET /api/v1/jobs/{id}` then answers `queued`, `running`, then `succeeded`. An id the mock didn't create gets a 404. Create one without the UI with `createJob()` (a `tools` job), `createJob('csnp')`, `createJob('hmmscore')`, `createJob('treegrafter')` or `createJob('refmap', ids, organism)` from `src/mocks/jobs.ts`; the organism is `ENDPU` unless given. A last argument, `{ panther }`, names the release a refmap, hmmscore or treegrafter job was sent, as the job's `versions.data` then names it; without one, the job names the default. `tests/setup.ts` forgets every mocked job after each test.
- **A mocked `csnp` job succeeds with mock data,** `csnpResult` in `src/mocks/data/jobs.ts`: family `PTHR00000`, made-up ages, messages and pDel values, and a "Not scored" row. No engine produced it. The mocked `POST` doesn't validate a `csnp` input.
- **A mocked `refmap` job maps the IDs it was sent against the organism it was sent,** `refmapResult(ids, organism)` in `src/mocks/data/jobs.ts`: one mapping per ID, in order. The form's example, six of `ENDPU`'s IDs, maps to the legacy service's answers (`EXAMPLE_MAPPINGS`, from `engine/tests/golden/refmap/out/test_geneList.out`), whatever the organism. Any other ID is mock data: whether it maps is decided by its characters alone, so the same ID always gets the same answer and about a third get none; the rest get made-up `PTHR00000:SF<n>` values. The mocked `POST` doesn't validate a `refmap` input.
- **A mocked `hmmscore` job succeeds with mock data,** `hmmscoreResult` in `src/mocks/data/jobs.ts`: the hit `PTHR00000:SF1`, named `MOCK FAMILY`, with E-value `7e-131` and score `439.0`, and an alignment whose first line says it's mock data. Every line of the alignment is 200 characters (`MOCK_ALIGNMENT_WIDTH`), wider than a phone, so the job page's alignment box has to scroll. The real API scores it against the HMM library, and on the data sample gives the example `PTHR18976:SF2`, "APOLIPOPROTEIN E". The mocked `POST` doesn't validate an `hmmscore` input. The mocked versions list hmmscore's data as PANTHER 19, so a mocked `hmmscore` job's page shows it.
- **A mocked `treegrafter` job succeeds with mock data,** `treegrafterResult` in `src/mocks/data/jobs.ts`: the graft `PTHR00000:SF1` at node `AN1`, graft point `PTN000000001`, protein class `PC00000`, GO terms `GO:0000001` and `GO:0000002`, and the annotation release `2026-08-28`. None of them is real, so their links lead to pages that don't exist. The real API grafts against the TreeGrafter data, and on the engine's fixture gives the example `PTHR18976:SF2` at `AN163`. The mocked `POST` doesn't validate a `treegrafter` input. The mocked versions list treegrafter's data as PANTHER 19, and `epa-ng` among the tools.
- **To show a job in another state,** such as `failed`, a 404 or a 500, override `GET /api/v1/jobs/:id` with `server.use(...)`. `src/mocks/data/jobs.ts` builds a job body in any status: `toolsJob(id, status)`, `csnpJob(id, status)`, `hmmscoreJob(id, status)`, `treegrafterJob(id, status)` or `refmapJob(id, status, ids, organism)`. For an `hmmscore` or `treegrafter` hit of your own, or a `null` hit, replace its `result`, as `tests/features/jobs/HmmscoreHit.test.tsx` and `tests/features/jobs/TreegrafterHit.test.tsx` do.
- **To test a `422` with field errors, or another failure to start a job,** override `POST /api/v1/jobs` with `server.use(...)`. See `tests/features/csnp/CsnpPage.test.tsx`, `tests/features/refmap/RefmapPage.test.tsx`, `tests/features/hmmscore/HmmscorePage.test.tsx` and `tests/features/treegrafter/TreegrafterPage.test.tsx`.
- **To serve a busy `503`,** override `POST /api/v1/jobs` with a problem-details body, status `503`, and a `Retry-After` header in seconds, as `tests/features/hmmscore/HmmscorePage.test.tsx` does. `startJob` adds `Retry-After`'s whole seconds to its error, and `submitProblem` (`src/components/`) tells a `503` with problem details, which is `busy`, from one without, which came from something in between and is `unreachable`. No service answers `501` any more: one with problem details is `failed`, "couldn't be started", as any other error, and one without is `unreachable`.
- **On Windows, a full Vitest run under load can time out a few cSNP and refmap tests** at the default 5 s. They pass alone, and in the next full run (`add-treegrafter-job`).
- **A test that renders a page of 100 table rows is slow under jsdom:** every query by role walks the whole table. Read a row's cells with `row.cells` rather than by role, and raise the test's timeout (see `tests/features/jobs/RefmapMappings.test.tsx`).
- **The mocked versions name cSNP's data, PANTHER 9, and two releases for refmap, hmmscore and treegrafter, 19 and 20, the default,** as the real API does from PANTHER 20's release (`add-panther-20`, step 4) (`data` in `src/mocks/data/versions.ts`), so the forms offer a choice of release. Each mocked job carries only its own service's entry for the release it was sent (`jobVersions`), as the API's jobs do. The UI shows what the API reports and never writes the release itself. To test a form with other releases, or with versions that fail, use `serveReleases` or `failVersions` from `tests/utils/releases.ts`.
- **The mocked species list has 8 of the 85 species,** with their real codes and names (`src/mocks/data/species.ts`), such as `HUMAN` and `MOUSE`. The real list is `GET /api/v1/csnp/species` ([api.md](api.md#the-species-list)). To test the form while the list loads or after it fails, override `GET /api/v1/csnp/species` with `server.use(...)`; when it fails, the form shows a box for the code instead.
- **The mocked organism lists have 7 of refmap's organisms each,** with their real codes, names and gene counts (`organismsByRelease` in `src/mocks/data/organisms.ts`): `ENDPU` and the others the tests search for, such as `ARAVE` and `ECO57`. `pusill` finds two of them, and `eco57` one of two E. coli strains. Release 19's and 20's differ by one, so a test can see an organism go: `AJECA` is only in 19's, `ACAPH` only in 20's. `GET /api/v1/refmap/organisms` answers the default's without `?panther=`, a listed release's with it, and a `404` problem for any other. The real list is `GET /api/v1/refmap/organisms` ([api.md](api.md)). The refmap form and the job page read it; override it with `server.use(...)` to test them while it loads or after it fails, as `tests/features/refmap/RefmapPage.test.tsx` and `tests/features/jobs/RefmapMappings.test.tsx` do.
- **Mantine's `Select` needs help under jsdom.** `tests/setup.ts` stubs `ResizeObserver` and `scrollIntoView`, and `tests/utils/render.tsx` renders with `MantineProvider env="test"`, which turns off transitions and portals. So a select's open options are inside `<main>`, labelled like the field: find the field by role, `combobox`. A click leaves the chosen option's label in the box, so clear it before typing a search.
- **The job page polls once a second,** with real timers. A test that waits for a status change raises its `findBy*` or `waitFor` timeout to a few seconds (see `tests/features/jobs/JobPage.test.tsx`). An `hmmscore` job is polled every 5 seconds once its `created_at` is 30 seconds past. A mocked one from `createJob('hmmscore')`, or from the mocked `POST`, is created when it's made, so it reaches `succeeded` in about 2 seconds; one built with `hmmscoreJob(id, status)` was created on 2026-10-29, as every other mocked job body was, so its page polls it every 5 seconds from the start. To test the change, set the clock with `vi.setSystemTime`, as the "checking a long job" tests in `tests/features/jobs/JobPage.test.tsx` do.
- **MSW 3 renamed `onUnhandledRequest` to `onUnhandledFrame`.** The behaviour is the same, but examples written for MSW 2 won't type-check. `tests/setup.ts` uses `onUnhandledFrame: 'error'`.
- **To render a page**, use `renderRoute(path)` from `tests/utils/render.tsx`. It wraps the page in the same store, theme and routes as the app.
- **To test what a render error shows,** make a component throw with `vi.mock` on its feature's `index.ts`, keeping the real route table, as `tests/app/routeErrors.test.tsx` does. Silence `console.error` there: React and React Router both log a caught render error.

Run one file, or one test by name:

```sh
npx vitest run tests/app/router.test.tsx
npx vitest run -t "goes back home"
```

## End-to-End Tests (Playwright)

Specs live in `e2e/`. They run in two projects, `desktop` (Desktop Chrome) and `mobile` (Pixel 7).

Run one spec, one test by name, or one project:

```sh
npx playwright test e2e/shell.spec.ts
npx playwright test -g "not-found"
npx playwright test --project=mobile
```

After a run, `npx playwright show-report` opens the HTML report.

### Modes

The app always calls a relative `/api/v1`. The mode decides what answers it.

| Mode | Command | What runs | API calls go to |
| ---- | ------- | --------- | --------------- |
| mock | `npm run test:e2e` | `build:e2e`, then `preview` on port 4173 | MSW, in the browser |
| api | `npm run test:e2e:api` | `build`, then `preview` on port 4173 | The real API at `API_PROXY_TARGET` (default `http://localhost:8000`) |
| site | `npm run test:e2e:site` | Nothing is built or started | Whatever API the site at `E2E_BASE_URL` uses |

Each run prints its mode and target first, for example `[e2e] mode: api, target: http://localhost:4173`.

- **Port 4173 must be free** in mock and api modes. Playwright never reuses a running server, because it could be a build for the other mode.
- **Point the api mode at another API** by setting `API_PROXY_TARGET`. It also works for `npm run dev:api` and `npm run preview`.
- **Site mode needs `E2E_BASE_URL`** and fails without it.
- **Api mode needs the cSNP data sample** in the API's data folder. Two `@api` specs score a real `csnp` job, so the API needs `blastp`, which only its image has, and the sample: with `docker compose up --build api`, fetch it into `.data/` first ([api.md](api.md#the-data-sample)). Without it, their jobs fail and the specs with them.

Setting the variables, in bash and in PowerShell:

```sh
API_PROXY_TARGET=http://localhost:9000 npm run test:e2e:api
E2E_BASE_URL=https://staging.example.org npm run test:e2e:site
```

```powershell
$env:API_PROXY_TARGET = 'http://localhost:9000'; npm run test:e2e:api
$env:E2E_BASE_URL = 'https://staging.example.org'; npm run test:e2e:site
```

To check site mode locally, start `npm run preview` in one terminal, then run `E2E_BASE_URL=http://localhost:4173 npm run test:e2e:site` in another.

### Tags

Tags choose which specs run in which mode:

| Tag | Use it for | mock | api | site |
| --- | ---------- | ---- | --- | ---- |
| (none) | Specs that need nothing from the API | yes | yes | yes |
| `@mock` | Specs that rely on specific mock data | yes | no | no |
| `@api` | Specs that need a live API | no | yes | yes |

Tag a spec with `test('...', { tag: '@api' }, async ({ page }) => { ... })`.

- **Site mode can point at a shared deployment.** Before tagging a spec `@api`, check it's safe to run there: for example, that submitting jobs to that site is acceptable.
- **Two `@api` cSNP specs score a real `csnp` job,** in site mode too:
  - one submits the release sample's first protein, P26439, with three substitutions, and checks the scores the legacy service gave them;
  - one chooses **Use an example**, checks that the form holds the example's golden input, human APOE with four substitutions, submits it, and checks its four rows against the legacy scripts' scores in `engine/tests/golden/csnp/example/apoe.out`. The sample scores it since `csnp-sample-3`, which holds its family, `PTHR18976`.

  A third starts a job for `MOUSE`, and doesn't wait for it.
- **The other `@api` cSNP specs create no job:** the API answers each with a `422`. One of them rewrites the request in flight with `page.route`, so the real API's `422` reaches the form; the form's own checks would otherwise stop the request.
- **One `@api` refmap spec creates a real `refmap` job,** in site mode too: it submits the form's example, six of `ENDPU`'s IDs, and checks the six mappings the legacy service gave them, an unmapped one included, and that the job page names Endocarpon pusillum. The spec chooses release 19, so the API needs 19's refmap data (`panther-engine refmap data fetch --panther 19`, [api.md](api.md)); without it, the job fails and so does the spec.
- **The other `@api` refmap specs create no job:** one checks the form offers the API's organism list, one rewrites an ID in flight with `page.route` so the real API's `422` is named on the IDs field, and one posts an invalid request directly. They need no data.
- **The hmmscore specs (`e2e/hmmscore.spec.ts`).** Untagged, one checks the empty form's error, with no notice. Two `@mock` specs score the example from the home page and check the mocked hit and alignment, and that the alignment scrolls sideways within its box, by keyboard too, while the page doesn't, on both projects. Two `@api` specs: one scores the example against the real API on release 19, which needs 19's hmmscore data sample in its data folder, and checks the hit's PANTHER ID, `PTHR18976:SF2`, and its name, "APOLIPOPROTEIN E", waiting up to 60 seconds; not its E-value, which depends on the library (`2.2e-133` on the sample, `7e-131` on the full library). The other rewrites the sequence in flight with `page.route`, adding a `-`, so the real API's `422` is shown on the sequence, and creates no job.
- **The treegrafter specs (`e2e/treegrafter.spec.ts`).** Untagged, two check the client's checks: the empty form's error, and a `~`, which HMM scoring takes, refused with nothing sent. One `@mock` spec grafts the example from the home page, checks the request's body, and the mocked graft and its links, which open in a new tab. Two `@api` specs: one grafts the example against the real API on release 19, which needs 19's TreeGrafter data in its data folder, the engine's fixture in development (`panther-engine treegrafter data install-fixture --panther 19`, [api.md](api.md#the-treegrafter-data)), and checks `PTHR18976:SF2`, node `AN163`, graft point `PTN002498710` and a GO term's link, waiting up to 120 seconds, with `test.setTimeout(150_000)`, since a graft can wait behind the HMM library's cap. The other adds a `~` in flight with `page.route`, so the real API's `422` is shown on the sequence, and creates no job.
- **An `@api` spec that waits for a real job sets `test.setTimeout(90_000)`,** as the cSNP, refmap, hmmscore and tools specs do; the treegrafter one sets 150 s. In a full api-mode run, a job can wait for a worker behind other specs' jobs, and an hmmscore job for the one that may run at once: the example's hmmscore job once waited 22.7 s, then ran 7.8 s, past Playwright's default 30 s per test (`wire-hmmscore`).
- **The refmap, hmmscore and treegrafter specs choose PANTHER 19** with `chooseRelease` (`e2e/release.ts`) before they submit, when the form offers a choice: the `@mock` ones check that the request names `"panther": "19"` and the job page says **Results from PANTHER 19.**, and the `@api` ones that the real job read release 19's data, the only release the data folder may have. So they pass with 20 the default since step 4, as before it.
- **`page.route` can't change an answer in mock mode:** MSW's service worker answers first. To serve a body the mocks don't, in every mode, replace `window.fetch` with `page.addInitScript`, as the versions spec without `tools` or `data` does (`e2e/versions.spec.ts`).
- **`e2e/contrast.spec.ts` measures WCAG contrast** of a field's description and error against the canvas, painting each colour on a canvas to read it as sRGB, since the tokens are `oklch()`.
- **One `@mock` refmap spec loads a file of 100,000 IDs** and pages through the mocked mappings, on both projects. It takes about 10 seconds a project.

## Build Settings

A build reads two settings from the environment. Our server's build uses their defaults, `VITE_API_BASE_URL` empty and `BASE_PATH` `/`, unless it passes `--build-arg`, as it does for `BASE_PATH` when the site is served under a path ([runbook-server.md](../deployment/runbook-server.md)). A build for another origin, such as GitHub Pages, would set both ([runbook-pages.md](../deployment/runbook-pages.md)).

| Variable | Default | What it sets |
| -------- | ------- | ------------ |
| `VITE_API_BASE_URL` | empty: the relative `/api/v1` | The API's URL, without `/api/v1`, such as `https://api.example.org`. Every call, and the footer's API docs link, goes to `<url>/api/v1`. Read only in `src/app/apiBaseUrl.ts` |
| `BASE_PATH` | `/` | The path the site is served under, such as `/panther-scoring-services/`. Vite's `base`, and the router's `basename` |

- **Every build writes `404.html`,** a copy of `index.html`, so a reload of a deep link on Pages starts the app.
- **A build with mocking on and `VITE_API_BASE_URL` set fails:** MSW only answers the relative `/api/v1`.
- **To try a Pages build locally,** in Git Bash, where `MSYS_NO_PATHCONV=1` stops `BASE_PATH` being rewritten into a Windows path:

  ```bash
  MSYS_NO_PATHCONV=1 VITE_API_BASE_URL=https://api.example.org BASE_PATH=/panther-scoring-services/ npm run build
  MSYS_NO_PATHCONV=1 BASE_PATH=/panther-scoring-services/ npm run preview   # http://localhost:4173/panther-scoring-services/
  ```

  The asset URLs in `dist/index.html` then start with `/panther-scoring-services/`, and `dist/404.html` is the same file.

## The Site in Docker

`frontend/Dockerfile` builds the production site with Node in a container, and serves it with nginx on port 8080, forwarding `/api/` to the API. To run it with the API image, from the repository root:

```bash
docker compose up --build web    # the site on http://localhost:8080, the API behind it
```

- **It's the production build:** no mock data, no dev server, no reload. Rebuild with `--build` after a change. Develop with `npm run dev` instead.
- **The build settings** above are build arguments: `docker build --build-arg BASE_PATH=/scoring/ frontend`.
- **The built files alone,** for another web server: `docker build --target site --output type=local,dest=<folder> frontend`.
- **CI's `web-image` job** builds it and checks the site, a deep link, caching, and `/api/` forwarded to a stand-in API.
- **Behind a network that re-signs TLS,** `npm ci` in the build fails until it trusts the network's CA: `docker build --secret id=ca,src=<the CA's .pem> frontend`.

How the server uses it is in [runbook-server.md](../deployment/runbook-server.md).

## Mocking in the Dev Server

`npm run dev` starts MSW and logs `[MSW] Mocking enabled.` in the browser console. Every page then shows a **Mock data** banner at the top, so a screenshot of mock results can't pass for real ones. Mocked jobs live in the page, so reloading a job's page in mock mode shows "Job not found"; against a real API, the job is still there. To develop against a real API instead, run `npm run dev:api`.

- **Which modes mock** is set in the `.env.*` files in `frontend/` (`VITE_API_MOCKING=on` or `off`): `dev` and `build:e2e` mock; `dev:api` and `build` don't.
- **One function reads it,** `isApiMocked()` in `src/app/mocking.ts`. Both MSW's start-up in `src/main.tsx` and the banner in `src/layout/AppLayout.tsx` ask it, so they can't disagree. In a Vitest test, turn it on with `vi.stubEnv('VITE_API_MOCKING', 'on')` and off again with `vi.unstubAllEnvs()` (see `tests/layout/AppLayout.test.tsx`).
- **A build without mocking ships nothing of MSW:** its JavaScript leaves out MSW and the banner, and `vite.config.ts` removes `mockServiceWorker.js`, which Vite copies from `public/`, from its `dist/`. After `npm run build`, `grep -rli -e msw -e "mock data" dist` finds nothing. `npm run check:no-mocks` checks a build for `mockServiceWorker` and "mock data"; `frontend/Dockerfile` runs it before it serves one.
