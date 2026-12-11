# Proposal

**Area:** frontend: one scenario in `scoring-ui`. No code changes.

## Why

Pull request #99 removes `.github/workflows/pages.yml`, but `scoring-ui`'s "No mock mode in a deployed build" still says the deploy workflow enforces it. The check still runs: `frontend/Dockerfile` runs `npm run check:no-mocks` after the build, so the image build fails, and CI's `web-image` job builds that image. The scenario should name what runs it.

## What Changes

- `scoring-ui`, "No mock mode in a deployed build": the scenario "The deployed build" says the image build from `frontend/Dockerfile` fails, not the deploy workflow. The requirement's text and its other scenario don't change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `scoring-ui`: one scenario of "No mock mode in a deployed build".

## Impact

- **Parity:** none. No service's output changes.
- **Code:** none. `frontend/Dockerfile` and `scripts/check-no-mocks.mjs` already do this.

## Open Questions

None.
