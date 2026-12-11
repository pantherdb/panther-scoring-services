# Tasks

## 1. The Spec

- [x] 1.1 `scoring-ui`, "No mock mode in a deployed build": the scenario names the image build from `frontend/Dockerfile`. Verify that `frontend/Dockerfile` runs `npm run check:no-mocks` after `npm run build`, and that `npx openspec validate fix-mock-check-spec --strict` passes

## Notes

### Next action

None: archived with #99.

### Blockers

None.

### Failed approaches

None.

### Lessons learned

- Removing a workflow or a script can leave a main spec describing it. Search `openspec/specs/` for its name before removing it.
