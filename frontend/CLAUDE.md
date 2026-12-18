# frontend/

The web UI for PANTHER's scoring services (`hmmscore`, `refmap`, `csnp`, `treegrafter`): for each, a form, a job status and a results table. The stack and why it was chosen are in [docs/design/frontend-stack.md](../docs/design/frontend-stack.md); this file is how we use it. The project-wide rules in [../CLAUDE.md](../CLAUDE.md) still apply.

## Before Claiming Anything Works

```bash
npm run type-check && npm run lint && npm test
npm run test:e2e        # Playwright, against a built app
```

## Folders: by Feature, Not by File Kind

```text
src/
├── app/            store, typed hooks, theme, router, API client. Wiring only, no feature UI
│   └── api/        RTK Query API, generated schema types, the wire module
├── layout/         the shell: header, footer, page frame
├── components/     shared UI used by more than one feature
└── features/
    └── <feature>/  its components, hooks, slice and selectors, together
tests/              mirrors src/ path for path; tests/setup.ts is Vitest's setup
e2e/                Playwright specs and fixtures
```

- A feature owns its components, hooks, slice and selectors. Its tests live at the mirrored path under `tests/`.
- A feature's `index.ts` exports only what other features need.
- Features don't import from each other's internals. Shared code moves to `components/` or `app/`.
- Make a feature folder when there is state, UI and logic that belong together. A single shared component goes in `components/`.
- Import with the `@/` alias (`@/features/...`), not long `../../` paths.

## Components

- **Function components with named exports.** No default exports.
- **Props as a local `type Props = { ... }`** above the component, destructured in the signature.
- **One concern per component.** If one fetches, computes and renders, split it. Past about 100 lines, something wants extracting: a hook, a subcomponent or a selector.
- **Stateful logic goes in a `useX.ts` hook** next to the component that uses it.
- **Show real loading and error states.** Never render "no data" when the request failed.
- **`aria-current="page"` only on a link to the page being shown.** A link that's current in its set but leads elsewhere, such as a job's service tab, takes `aria-current="true"`.

## React Compiler and the Rules of React

The app builds with the React Compiler, and `react-hooks` 7 fails the lint on what the compiler can't handle.

- **Don't hand-write `useMemo` / `useCallback` for performance.** The compiler does it. Keep them only where identity is part of the behaviour.
- **Don't read refs while rendering.** Read them in effects and handlers.
- **Don't set state in an effect to follow a prop.** Derive the value while rendering, or set it while rendering behind a guard.
- **Don't read the clock while rendering.** Take the time from a hook, so the render is pure.
- **Don't define components inside components.**
- **Effects must be idempotent.** StrictMode runs them twice in development and tests.
- **A reducer reads its starting state once, on mount.** A link to the page already shown changes the location but keeps the component, so don't derive from the location what the reducer's state should say: put the flag in the state, and key the component on `location.key` when the link should start it afresh.
- **When a lint rule is wrong**, disable it on that line with a comment saying why. Never disable it for a file.

## Styling: Mantine for Controls, Tailwind for the Rest

**Mantine** for components with real behaviour:

- Controls: `Button`, `ActionIcon`, `TextInput`, `Textarea`, `Select`, `MultiSelect`, `Checkbox`, `Switch`, `SegmentedControl`, `Tooltip`
- Structure: `AppShell`, `Modal`, `Drawer`, `Menu`, `Popover`, `Tabs`, `Accordion`, `Table`
- Forms and feedback: `notifications`, `Loader`, `Alert`, `Badge`, `Progress`. `useForm` is in `@mantine/form`, which isn't installed, so the cSNP form keeps its draft in a reducer; adding the package needs a proposal
- **Give a `Select`, `Autocomplete` or `MultiSelect` `comboboxProps={{ floatingStrategy: 'fixed' }}`.** Otherwise, on a phone, opening one below the fold scrolls the page to the top and hides its options (the cSNP species field).
- **A code chosen from an API list, such as cSNP's species or refmap's organisms, is a `CodeListField`** (`src/components/`): a searchable `Select` by name and code once the list has loaded, sorted by name; a disabled one while it loads; and a box for the code, with a button to load the list again, when it fails. The draft holds the code either way, and the form checks it against the list only once it has loaded. A code the list doesn't name, such as a resubmitted job's, shows as the code itself, never as a blank field. Its texts are props; give a long list a `limit`, as refmap's 1,533 organisms have.

**Tailwind** for layout, spacing, text and surfaces. Don't use Mantine's styled wrappers:

| Don't use | Use instead |
| --------- | ----------- |
| `<Group>` | `<div className="flex items-center gap-2">` |
| `<Stack>` | `<div className="flex flex-col gap-2">` |
| `<Text>` | `<p>` or `<span>` with Tailwind text classes |
| `<Card>`, `<Paper>` | `<div className="rounded-xl bg-white p-6 shadow-sm">` |
| `<Divider>` | `<hr className="border-hairline" />` |

- **Use the scale and the tokens.** Tailwind's steps and the tokens in the `@theme` block are the vocabulary: `text-sm`, not `text-[13px]`. If you need a value twice, add a token.
- **Name colours by their job, not their hue.** `text-primary-700` or `text-danger`, not `text-blue-700`. Every colour is defined once, in `@theme`.
- **Colour Mantine through the theme** (`src/app/theme.ts`), not through stylesheet overrides or `!important`. The theme reads the `@theme` colours as CSS variables (`var(--color-primary-600)`). `@theme static` makes Tailwind emit every token, even ones no class uses. Mantine can't compute contrast for `var()` colours, so don't rely on `autoContrast`.
- **Mantine's own text colours go through `cssVariablesResolver`** in `src/app/theme.ts`: a field's error is `--color-danger` and its description `--color-ink-muted`, since Mantine's defaults fail WCAG AA. Pass it to every `MantineProvider`, as `src/main.tsx` and `tests/utils/render.tsx` do. `e2e/contrast.spec.ts` measures the contrast in a browser.
- **No inline `style={{}}`** except for values computed at runtime.

## State and Data

- **Every API call goes through RTK Query** in `src/app/api/`. No `fetch` or `axios` in components.
- **Types come from the OpenAPI schema.** Run `npm run api:types` after the API changes; a renamed field then fails `tsc` instead of failing in the browser. Never hand-write a type the schema already has.
- **One module converts between the API's shapes and the app's.** If the API speaks snake_case, only that module renames fields. It's `src/app/api/wire.ts`.
- **Ask `isApiMocked()` (`src/app/mocking.ts`) whether the API is mocked;** don't read `VITE_API_MOCKING` anywhere else. It starts MSW and shows the mock data banner, and tests switch it with `vi.stubEnv`. Vite copies `public/` into every build, so `vite.config.ts` drops MSW's worker script from builds without mocking.
- **The API's URL comes from `apiBaseUrl()` (`src/app/apiBaseUrl.ts`),** the one place that reads `VITE_API_BASE_URL`: empty means the relative `/api/v1`. Don't build an API URL anywhere else; only MSW's handlers in `src/mocks/` name the relative `/api/v1`, which is all a mocked build calls.
- **The site may be served under a base path** (`BASE_PATH`, such as `/panther-scoring-services/` on GitHub Pages). Navigate with the router's `Link` and `navigate()`, which add it; never write an absolute `href` to a page of the app. Every build writes `404.html` for Pages' deep links. The settings are in [docs/testing/frontend.md](../docs/testing/frontend.md#build-settings).
- **The four services are listed once, in `src/app/services.ts`:** the header's tabs and the home page's cards read it. Each has a form; the coming-soon mark went with `add-treegrafter-job`, since the project's scope is these four.
- **The sequence forms share their checks:** `components/sequence.ts`'s `checkSequence` normalises and counts as the API does, and each form passes its own `SequenceRules` (HMM scoring's `HMMSCORE_SEQUENCE`, TreeGrafter's `TREEGRAFTER_SEQUENCE`, cSNP's `CSNP_SEQUENCE`), so they can't drift. APOE, the example, is `components/apoe.ts`.
- **A service with more than one PANTHER release offers a choice on its form,** `ReleaseField` (`src/components/`), read from the versions report with `useServiceReleases` (`features/versions`): newest first, the default marked and chosen. Never hard-code a release. The form sends `sentRelease(releases, picked)`, the picked release if the service lists it and otherwise the default, and none while the report is unknown or failed, so the form still works and the API reads its default; `withRelease` (`app/api/wire.ts`) leaves `panther` out of the request then. The job page names the release a job read, from its `versions.data`.
- **Fetch a release's list for `askedRelease`,** empty for the default's, as refmap's organisms are. The list fetched before the versions report loads is then the one used after, not fetched again under the default's name: a second fetch redrew the form while the deferred count of a 100,000-ID file waited behind it, past the e2e spec's limit (`add-panther-20`). The refmap form keeps an organism the new release's list has, and clears one it lacks with a note on the field.
- **Links out of the app are built in `src/app/links.ts`** (pantherdb.org's family and protein class pages, AmiGO's term page) and drawn with `components/ExternalLink.tsx`, which opens a new tab with `rel="noopener noreferrer"` and says so in the link's name.
- **"Edit and resubmit" keeps a job's input as typed in the tab's session storage** (`features/jobs/keptInput.ts`), at most 20 jobs and none over 1,000,000 characters, since the API never returns it. A form reads it from the router state `{ editJob }`, never from the URL, and only when it has every box in `src/app/formFields.ts`; a new box goes there. The form page keys the form on `location.key`, so following its tab starts it afresh. `tests/setup.ts` clears session storage after each test.
- **Poll job status with RTK Query's `pollingInterval`**, and stop when the job finishes or fails.
- **A job this build doesn't know is `null`, not loading.** `fromWireJob` gives `null` for a `service` or `status` it doesn't know, as an API newer than the site can send; the job page then says it can't show the job, and stops checking. `WireJob` and `JobRequest` come from the schema's `paths`, so a service the API adds fails `type-check` until `fromWireJob` has a case for it (`fix-job-page`).
- **The job page is keyed by the job id** (`JobRoute`), so going from one job's page to another's never shows the first job's result or keeps its page's state.
- **Open a started job with `useOpenStartedJob`, never with `navigate` directly.** It opens the job's page only if the user is still where the submit started; one who has gone elsewhere stays there. Following the page's own link counts as leaving, so key what starts the job on `location.key`, as the forms and the home page's tools check are. `startJob` returns only the new job's id. In tests, `tests/utils/startedJobs.ts` waits until a started job has been handled, instead of a fixed wait.
- **Read `currentData`, not `data`, when only the current argument's result may show,** as the header's job tab does. While the next argument loads or fails, `data` is still the previous one's.
- **Show "loading" when there's no data, not from `isLoading`.** While a request is retried after an error, RTK Query reports `isError` and `isLoading` both false, so a page that keys on them shows nothing.
- **Read the store only through the typed hooks** in `src/app/hooks.ts` (`useAppSelector`, `useAppDispatch`). The lint refuses the plain `react-redux` hooks.
- **Put state in the smallest place that works.** Form drafts and open/closed toggles live in component state. A slice is for state that several features share.
- **Don't store derived data.** Compute it with a selector; use `createSelector` when it builds new arrays or objects.
- **A form whose inputs depend on each other keeps its draft in a reducer**, tested on its own.

## cSNP-Specific Rules

- **Never hard-code the thresholds, the prediction labels or the pDel values.** Which thresholds and pDel bounds are right (180/380 vs 200/450 Mya, exclusive vs inclusive) is still an open question; show what the API returns.
- **A job's results have their own URL** (`/jobs/:id`), so a reload or a shared link shows the same results.
- **Show the versions the API reports** (PANTHER library, BLAST+, engine) with the results, so a score can be traced to the data behind it.
- **No build details on screen.** No ports, environment variables or commands in anything a user reads, error pages included. Log them with `console.warn` behind `import.meta.env.DEV`.
- **Every route in `src/app/router.tsx` has an `errorElement`.** A page route gets `ErrorPage` (`src/components/`), so the header and footer stay; the root route gets `RootError` (`src/layout/`), which redraws the header. Without one, a render error shows React Router's developer screen, stack trace included, and it ships in the production bundle. A new route gets `errorElement: <ErrorPage />`.

## TypeScript

- Strict mode, plus `noUnusedLocals`, `noUnusedParameters` and `noFallthroughCasesInSwitch`.
- `import type` for type-only imports (the lint enforces it).
- No `any`, `@ts-ignore` or `as unknown as T` without a comment saying why. Use `unknown` at boundaries and narrow it.
- Prefer `type` to `interface` unless you need declaration merging.
- Unused parameters are allowed with a leading underscore (`_event`). `noUnusedLocals` exempts no local, underscore or not, so an exhaustiveness check takes its `never` as a parameter, as `unknownService` does in `fromWireJob` (`fix-job-page`).

## Tests

- **Tests live in `tests/`, never in `src/`.** Vitest only collects `tests/**/*.test.{ts,tsx}`, so a test left in `src/` shows up as missing rather than running from the wrong place.
- **Test what the user sees and does.** Query by role and label, interact with `user-event`, assert on visible output. No snapshots of every `div`, no asserting on class names.
- **Test reducers and selectors directly**, without rendering.
- **Mock at the API boundary**, not deep inside components.
- **Keep a success test beside every test of a failure state.** A test that expects an error message also passes when every request fails for some other reason. One did, before `tests/setup.ts` made relative URLs work under Vitest.
- **Tests run with reduced motion.** `tests/setup.ts` reports reduced motion to every `matchMedia` query, so Mantine transitions take no time and can't fire after a test has finished.
- **Two Mantine features crash under jsdom:** `Textarea`'s `autosize` (it reads `document.fonts`) and `Table.ScrollContainer` (it needs `ResizeObserver`). Use fixed `rows` that resize vertically, and a Tailwind `overflow-x-auto` wrapper around the table.
- **`Select` needs `ResizeObserver` and `scrollIntoView`,** which `tests/setup.ts` stubs as no-ops, and `MantineProvider env="test"` (`tests/utils/render.tsx`): without it, the dropdown is hidden, because jsdom gives it no layout. With it there are no portals, so the open list of options is inside the form, labelled like the field. Find the field by its role, `combobox`.
- **In tests, import `RouterProvider` from `react-router`, not `react-router/dom`.** Under Vitest, `react-router/dom` loads React Router's CommonJS build, which doesn't share context with the ESM build that `Outlet` and `Link` use. The layout renders, but `<Outlet />` stays empty, with no error. `tests/utils/render.tsx` already does this; `src/main.tsx` keeps `react-router/dom`, which is right in the browser.

### End-to-end

- **Run against a built app served statically**, not the Vite dev server. The dev server compiles modules on first request, and that makes specs flaky under load.
- **Two projects: desktop and mobile**, because layouts differ by width.
- **Assert on behaviour, not on copy.** Wording changes; rules don't.
- **Don't wait for `networkidle`.** Wait for the element you need.
- **A spec that chooses something must choose what isn't the default,** or check that the choice took. A helper that returns when it finds nothing to choose waits first for the page it searches, as `chooseRelease` (`e2e/release.ts`) waits for the form: before it, the refmap spec chose nothing, and passed only while the release it meant was the default (`add-panther-20`).
- **Files a spec imports from `src/`, such as mock data, import each other with relative paths.** Playwright doesn't resolve the `@/` alias.

## Lint and Format

- ESLint 9 flat config: `@eslint/js`, `typescript-eslint`, `eslint-plugin-react`, `react-hooks` (recommended-latest), `jsx-a11y`, then `eslint-config-prettier` last.
- Prettier owns layout: no semicolons, single quotes, `printWidth` 100, `arrowParens: "avoid"`, `trailingComma: "es5"`, LF line endings, `prettier-plugin-tailwindcss` to sort classes.
- Don't fight the formatter, and don't reformat files you aren't otherwise changing.
- **On Windows, a script that edits files must write LF.** Python's `write_text` writes CRLF there: use `write_bytes`, or `newline="\n"`. `.gitattributes` normalises line endings on commit, but `format:check` and the diff see the CRLF first (`fix-job-page`).

## Anti-patterns

- Fetching in leaf components; fetch once higher up and pass data down.
- One giant `App.tsx` or page component.
- Redux for transient UI, or component state for something several features need.
- Reaching into another feature's internals.
- `useMemo` on a module-level constant.
- Adding a UI library, CSS-in-JS or CSS Modules.
