# Deployment

How the service gets deployed, and a record of each deployment.

## What Goes Here

| File | Contents |
| ---- | -------- |
| `runbook-<topic>.md` | Steps that repeat, such as `runbook-deploy.md`, `runbook-rollback.md` or `runbook-new-panther-release.md`. Not dated: keep them current |
| `YYYY-MM-DD-<environment>.md` | A record of one deployment, for example `2026-12-01-staging.md` |

## Runbooks

| Runbook | What it covers |
| ------- | -------------- |
| [runbook-pages.md](runbook-pages.md) | Publishing the frontend to GitHub Pages, pointed at the API. Not used: the frontend is served from our server, and the workflow was removed on 2026-12-08 |
| [runbook-server.md](runbook-server.md) | Building the frontend on our server with Docker, and serving it beside the API; the API's data for each PANTHER release, its container, serving a new release, and checking each release |

## What a Deployment Record Includes

- Environment, date, and who deployed.
- Versions: image tags, PANTHER data versions (the current release, and the frozen cSNP data), BLAST+, HMMER3 and EPA-ng versions, and the pinned `treegrafter` commit.
- What changed since the last deployment.
- Any manual steps, and anything that went wrong.
- How to roll back.

**Never put secrets here**: no passwords, tokens or private hostnames. Say where a secret is stored, not what it is.
