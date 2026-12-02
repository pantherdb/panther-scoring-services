# Tasks

## 1. Types and Conversion

- [x] 1.1 `src/app/api/wire.ts`:
  - `WireJob` becomes `GET /api/v1/jobs/{job_id}`'s `200` body, and `JobRequest` `POST /api/v1/jobs`' request body, both from `paths` in `schema.d.ts` (design.md, decision 3);
  - `fromWireJob` returns `Job | null`: `null` for a service none of its cases knows, or a status missing from a `Record<JobStatus, true>` of known statuses (decision 1).

  Verify:
  - `npm run type-check` passes;
  - adding a stand-in service to the union locally makes `type-check` fail at `fromWireJob`, and so does a stand-in status at the `Record`. Not committed.
- [x] 1.2 `src/mocks/jobs.ts` imports `WireJob` from `wire.ts` instead of its own union. Verify `npm run type-check` and `npm test -- --run` pass, and `npm run check:no-mocks` after `npm run build`.
- [x] 1.3 `jobsApi.ts`:
  - `getJob` is `build.query<Job | null, string>`;
  - `startJob` is `build.mutation<string, JobRequest>`, returning the new job's `id` (decision 2).

  Verify `type-check`, with the four callers updated in 3.x.

## 2. The Job Page

- [x] 2.1 `useJob.ts` stops polling when the cached job is `null`, as for a finished one. `JobPage.tsx` shows a new `JobCantBeShown` for `null`: fixed text saying the job may come from a newer version of the scoring service, and a button that reloads the page. `undefined` still shows "Loading the job…". Verify in `tests/features/jobs/JobPage.test.tsx`, each case beside a known job's:
  - a job with `service: "future"`: the page says it can't show the job, shows no status, result or "future", and the poll count stays at 1 after 2.5 s;
  - a `csnp` job with `status: "paused"`: the same.

  Spec: A job the page can't show.
- [x] 2.2 `src/app/router.tsx`: `jobs/:id` renders a `JobRoute` that keys `JobPage` by the id (decision 4). `JobPage` takes `id` as a prop. Verify in `JobPage.test.tsx`, with the router `renderRoute` returns:
  - **The navigation:** from a succeeded `csnp` job at `/jobs/<a>`, `router.navigate('/jobs/<b>')`, with B's `refmap` answer held back.
  - **While B loads:** the page says the job is loading, and shows neither the `csnp` heading nor its score table.
  - **Once B is released:** the `refmap` job shows.
  - **Back at A:** returning to `/jobs/<a>` shows A again.

  Spec: Job page at its own URL, From one job's page to another's.

## 3. Opening a Started Job

- [x] 3.1 `tests/utils/render.tsx`: `renderRoute` takes a `strict` option that wraps the app in `StrictMode`. Verify an existing `JobPage` test passes with `strict: true`.
- [x] 3.2 A hook in `src/features/jobs/` that opens a started job only from where it was started (decision 5), exported from `features/jobs`. It covers:
  - the location key kept in a ref by an effect, and set to `null` in its cleanup;
  - the key read when the submit starts;
  - navigating to `/jobs/<id>` only if the ref still holds that key.

  Verify through 3.3 to 3.6.
- [x] 3.3 `StartToolsCheck.tsx` uses the hook. Verify in `tests/features/jobs/StartToolsCheck.test.tsx`, under `strict: true`:
  - with the `POST` held back, clicking the cSNP tab, then releasing a `202`, stays at `/csnp`;
  - the existing start-a-check test still opens the job.

  Spec: Start a tools check from the home page, Leaving while the check starts.
- [x] 3.4 `useSubmitCsnp.ts` uses the hook and `startJob`'s id. Verify in `tests/features/csnp/CsnpPage.test.tsx`, under `strict: true`:
  - submitting, going to `/refmap` before a held `202` is released, stays at `/refmap`;
  - the job's input is still kept;
  - the existing "opens its job" test passes.

  Spec: Leaving the cSNP form while the job starts.
- [x] 3.5 `useSubmitRefmap.ts`, the same. Verify in `tests/features/refmap/RefmapPage.test.tsx`: going to `/` before the `202` stays at `/`. Spec: Leaving the refmap form while the job starts.
- [x] 3.6 `useSubmitHmmscore.ts`, the same. Verify in `tests/features/hmmscore/HmmscorePage.test.tsx`: going to `/refmap` before the `202` stays at `/refmap`. Spec: Leaving the HMM scoring form while the job starts.

## 4. Docs and Final Check

- [x] 4.1 `docs/manual-qa/02-csnp-form.md`, `03-refmap-form.md` and `04-hmmscore-form.md`: one test case each, numbered after the file's last. Submit, then click another tab before the job page opens; the page stays where the tester clicked. In the browser's network panel, throttle the connection to see it. Verify `npx markdownlint-cli2` passes.
- [x] 4.2 `frontend/CLAUDE.md`: under State and Data, a line saying:
  - a job the app doesn't know is `null`, not loading;
  - the job page is keyed by the job id;
  - a started job opens through the hook, never through `navigate` directly.

  Verify `npx markdownlint-cli2` passes.
- [x] 4.3 Final check:
  - **In `frontend/`:** `npm run api:types:check`, `format:check`, `lint`, `type-check`, `npm test -- --run` and `npm run test:e2e` pass.
  - **From the root:** `npx markdownlint-cli2` and `npx openspec validate --all --no-interactive` pass, and `npx openspec validate fix-job-page --strict` passes.

## 5. Review Fixes (#93)

- [x] 5.1 `HomePage.tsx` keys `StartToolsCheck` on `location.key`, so following the site's title starts the check afresh and counts as leaving. The `scoring-ui` delta says that following a page's own link counts as leaving, for the home page and the three forms. Verify in `StartToolsCheck.test.tsx`: following the title while a check starts gives a fresh, enabled action, and stays at `/`.
- [x] 5.2 `useShownJobService.ts` reads `currentData`, not `data`, so the header marks no service's tab while the next job loads or once it isn't found (FE-5). Verify in `JobPage.test.tsx`: the job-to-job test checks the header's tab, and a new test covers a next job that isn't found.
- [x] 5.3 `tests/utils/startedJobs.ts` waits until the started job has been answered and handled, from RTK Query's running mutations, and gives its id. The leaving tests for the tools check and the three forms use it instead of a fixed wait, and check the kept input through the job page's **Edit and resubmit**, not `keptInput.ts`'s storage key.
- [x] 5.4 `docs/manual-qa/02`, `03` and `04`: each intro, "Before You Start" and time estimate counts the new real-API case.
- [x] 5.5 Final check: in `frontend/`, `format:check`, `lint`, `type-check` and `npm test -- --run`; from the root, `markdownlint-cli2` and `openspec validate fix-job-page --strict`.

## Workflow follow-up

- **Review:** the frontend developer approves the code and the `scoring-ui` delta.
- **After the implementation merges,** archive with `/opsx:archive`. Before that, move into `frontend/CLAUDE.md` or `docs/` any lesson that applies beyond this change.
- **`add-treegrafter-job`:** its regenerated types will fail `type-check` until `fromWireJob` and the job page handle `treegrafter` (design.md, Risks).

## Notes

### Next action

The review fixes for #93 are done (2026-12-01). Next: the reviewer checks them, then `/opsx:archive` once #93 merges.

### Blockers

None.

### Failed approaches

- **`return null` after `fromWireJob`'s switch (1.1, 2026-11-30).** It handled an unknown service at runtime, but a service added to the schema then fell through to `null` too, so `type-check` no longer failed. A `default` that passes `wire` to a function taking `never` keeps both.
- **`const _unknown: never = wire` for that check (1.1, 2026-11-30).** `noUnusedLocals` flags it: the underscore exempts parameters only, not locals. The `never` goes in a parameter instead (`unknownService`).
- **Counting kept inputs by the storage prefix (3.4, 2026-11-30).** `keptInput.ts` keeps its order under the same prefix (`panther-scoring:input:order`), so one kept job showed as two keys. The tests read the order list instead, and since 5.3 check **Edit and resubmit** on the job's page.
- **Waiting a fixed time after releasing the `202` (3.3 to 3.6, 2026-11-30).** The wait started before the response had even arrived, so on a slow run a test of "nothing opened" could pass before the page had a chance to open anything. Since 5.3, `startedJobs` waits for the started job to be handled first.

### Lessons learned

- **Each test was checked against the bug it covers (2026-11-30).** Without `JobRoute`'s `key`, the id-change test fails at "Loading the job…". With the hook always navigating, all seven "stays" tests fail and the "opens the job" tests still pass. A stand-in service or status in `schema.d.ts` fails `type-check` at `fromWireJob` and at `KNOWN_STATUSES`, and at the other `Record`s over services and statuses.
- **Python's `write_text` writes CRLF on Windows.** Editing a file with a script there needs `write_bytes` or `newline="\n"`; `.gitattributes` would normalise it on commit, but `format:check` and the diff show it first.
- **Keying a page on `location.key` decides whether its own link counts as leaving (5.1, 2026-12-01).** A page that isn't keyed stays mounted with the old key, so a job it started never opens and says nothing.
- **`useQueryState`'s `data` keeps the last result while the next argument loads or fails (5.2, 2026-12-01).** Anything that must show only the current argument's result reads `currentData`.
- **Final check (4.3, 2026-11-30).** In `frontend/`: `api:types:check`, `format:check`, `lint`, `type-check`, `npm test -- --run` (568 in 36 files), `build` with `check:no-mocks`, and `test:e2e` (48 passed). From the root: `markdownlint-cli2` and `openspec validate --all` pass, and this change is valid with `--strict`. `test:e2e:api` wasn't run.
