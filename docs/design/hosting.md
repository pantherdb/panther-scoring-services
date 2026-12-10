# Hosting

**Status:** Proposed, 2026-10-30. Revised 2026-12-04: the frontend isn't deployed to GitHub Pages. It's served from our server beside the API, at one address, so its calls need no CORS ([runbook-server.md](../deployment/runbook-server.md)). Of the Pages setup below, the workflow was removed on 2026-12-08, so Pages would need it restored first ([runbook-pages.md](../deployment/runbook-pages.md)). The `404.html` and the API's CORS setting remain in the code, unused.

## Proposal

The frontend is published to GitHub Pages as static files. The API runs on a server of ours, reachable over HTTPS at a public hostname, and the frontend calls it there.

```text
Browser ──> GitHub Pages: the built frontend, static files only
   │
   └──> https://<API hostname>/api/v1 ──> HTTPS front end on our server
                                            └──> the api image
                                                   └── the full cSNP data, read-only
```

## Why

- **GitHub Pages fits the frontend.** The frontend builds to static files, and Pages serves them free for a public repository, deployed from CI. There's no server to run for it.
- **The API needs a real machine.** It runs BLAST+ in worker processes, and reads the full cSNP data (about 20 GB), and later the PANTHER 19 data for the other services. A static host can't run it.

## What the Server Provides

These are requirements, not instructions. The server already runs other things, so how each is met is the engine developer's call.

- **HTTPS at a public hostname.** The Pages site is HTTPS, and browsers block an HTTPS page's calls to an HTTP API (mixed content).
- **The API isn't exposed directly.** Requests reach it only through the HTTPS front end.
- **Nothing else on the server is disturbed:** no clash with its ports, its users or its resources.
- **The `api` image, run with Docker.** It restarts on its own, with `PANTHER_API_JOB_WORKERS` set for the machine. Each running job uses one worker process.
- **The full cSNP data,** mounted read-only, with `PANTHER_DATA_DIR` naming it ([engine.md, "Using the Full Library"](../testing/engine.md#using-the-full-library)).
- **A way to see that it's up:** `GET /api/v1/health`, and the API's logs.

### Options for the HTTPS Front End

- **A reverse proxy the server already runs,** given a new hostname or path for the API. If there is one, this is likely the simplest.
- **A new reverse proxy:** Caddy, which gets and renews certificates on its own, or nginx with certbot.

A hostname of its own and a path on an existing hostname both work. The frontend's API URL is set when it's built, so it can include a path.

## What the Frontend and API Need

These are tracked as an OpenSpec change, separate from the server work. The two meet at the API's hostname.

- **Frontend:**
  - the API's URL, set at build time (today it calls `/api/v1` on its own origin);
  - Vite's base path, if the site is a project page under `/panther-scoring-services/`;
  - a `404.html` fallback, so that a link such as `/jobs/<id>` survives a reload;
  - a workflow that builds the site and deploys it to Pages, never in mock mode.
- **API:** CORS allowing the Pages origin, as a setting.

The OpenSpec change `deploy-frontend-to-pages` (#39) adds these. Every value the server decides is a setting, so going live is setting them, not changing code ([runbook-pages.md](../deployment/runbook-pages.md)):

- `PANTHER_API_URL`, a repository variable: the API's URL, built into the site;
- `PAGES_BASE_PATH`, a repository variable: `/panther-scoring-services/` unless set, `/` for a custom domain;
- `PANTHER_API_CORS_ORIGINS`, on the server: the Pages origin, such as `https://pantherdb.github.io`.

## Getting the Image to the Server

- **For now:** built on the server from a tagged commit of `main` (`docker build --target api`).
- **Later:** CI publishes the image to GitHub's container registry, and the server pulls a tag. That keeps the image the server runs the same as the one CI tested.
- **Building on the server needs its CA certificate** (found on #61, 2026-11-05). The server re-signs TLS, so a build's downloads fail unless they trust its CA: `npm ci` for the site, and apt, curl, micromamba and uv for the API image. `frontend/Dockerfile` takes the CA as a build secret ([runbook-server.md](../deployment/runbook-server.md#the-servers-ca-certificate)); the root `Dockerfile` doesn't yet. A published image needs no downloads on the server, which weighs toward publishing.
- **What publishing would need,** from the review of a first version on #61:
  - push the image CI checked, not a second build of the same commit;
  - always push the commit's SHA tag, and move `main` only from the head of `main`, so it can't go back to an older build;
  - publish the API image only after the engine's tests and parity goldens pass, since it contains the engine.

## The Frontend on Our Server Instead

The server can also serve the frontend, beside the API at one address: `frontend/Dockerfile` builds it with Docker, as a `web` container or as files for the server's own web server ([runbook-server.md](../deployment/runbook-server.md)).

- **One origin:** the site calls the relative `/api/v1`, so no CORS, and no mixed content while the API has no trusted HTTPS certificate.
- **The same build as Pages:** the server's build is the one users get. Pages would need its workflow restored first ([runbook-pages.md](../deployment/runbook-pages.md)).
- **The same routine as the API:** built on the server from the repository, with no Node there, and the server's CA certificate.

## A Public API

- **Running jobs are bounded** by the number of workers, but waiting jobs aren't: they queue in memory. Options are a cap on waiting jobs in the API, a rate limit at the front end, or both.
- **Jobs are kept in memory,** so a restart loses them, and their links stop working. That's the current design (`scoring-jobs`); whether it's acceptable for a public site needs team verification.

## Records

Deployments are recorded in `docs/deployment/`: [runbook-server.md](../deployment/runbook-server.md) for the API and the frontend, and a dated record for each deployment, as [its README](../deployment/README.md) says. This repository is public, so they hold no secrets, IP addresses or private hostnames.

## Open Questions

Each needs team verification.

- **Who manages the API hostname's DNS.**
- **How the API fits beside what already runs on the server.**
- **Limits for a public API,** as above.
- **When CI should start publishing the image,** and whether the root `Dockerfile` should take the server's CA meanwhile. Both images, if the site is served from the server.

Answered:

- **The API's public hostname:** `scoring.pantherdb.org`, on the server from #34, which the PANTHER website already uses (mugitty on #95, 2026-12-03).
- **The Pages address:** not needed. The frontend is served from the server, not Pages (2026-12-04).

## Review

| Reviewer | Covers | Status |
| -------- | ------ | ------ |
| Engine developer | The server: what it provides, and the HTTPS front end | Pending |
| Frontend developer | GitHub Pages and the frontend's build | Pending |
| API developer | CORS, and the limits for a public API | Pending |
