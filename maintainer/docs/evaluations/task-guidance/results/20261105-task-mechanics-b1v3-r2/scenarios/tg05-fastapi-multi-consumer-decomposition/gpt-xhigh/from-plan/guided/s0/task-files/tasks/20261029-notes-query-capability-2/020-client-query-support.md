# Expose notes queries through the reusable Python client

Extend the reusable client to expose the settled API query capability while preserving `list_notes()` behavior when called without arguments.

Parent Task: tasks/20261029-notes-query-capability-2/000-main.md
Depends On: tasks/20261029-notes-query-capability-2/010-api-query-contract.md

## Requirements checklist

- [ ] Expose the API's agreed pagination, sorting, and optional filtering capability through the reusable client.
- [ ] Preserve the existing no-argument `list_notes()` behavior and result shape.
- [ ] Document the supported client interface and compatibility behavior.

## Open questions

- **Requirement questions inherited from the API:** The API query names, bounds, defaults, sort behavior, filter semantics, and parameterized response shape must be settled in `tasks/20261029-notes-query-capability-2/010-api-query-contract.md` before the client interface is finalized.

## Supporting details

- **Facts:** `NotesClient.list_notes()` currently calls `transport.get("/notes/")` and returns `.json()`.
- **Facts:** The current client test uses a minimal fake transport and checks only that the result is a list.
- **Constraint:** Client parameters and request serialization must correspond to the settled public API contract; do not introduce a separate client-only interpretation.

## Execution plan
Status: Draft

The reusable client owns a Python-facing interface that maps directly to the finalized API query contract. Add optional arguments and serialize only the supported values into the collection request. A call with no arguments must continue to issue the existing unparameterized request and return the decoded response unchanged. Do not settle argument names, defaults, or return types independently of the API contract.

Add focused tests for parameter forwarding/serialization and the unchanged no-argument call. Keep these tests at the client boundary, then rely on the CLI full-path integration test in `tasks/20261029-notes-query-capability-2/030-cli-query-support.md` to prove that the actual client and API work together over HTTP. Update the client README in the same change.

### Implementation decisions and open questions

- This task depends on the approved API contract in `tasks/20261029-notes-query-capability-2/010-api-query-contract.md`.
- Client method parameters and their defaults remain open until API query semantics are approved.
- Preserve the existing decoded response without introducing a new result wrapper unless the approved API contract requires and explicitly defines one.

### Documentation

- Update `packages/notes_client/README.md` with the supported query arguments and an example based on the finalized contract.
- State that calling `list_notes()` without arguments retains the current behavior.

### Task checklist

- [ ] Map the settled API contract to the client method interface.
- [ ] Implement query forwarding while preserving the no-argument call.
- [ ] Add focused client tests for forwarding and compatibility.
- [ ] Update the client README.

### Requirement verification

- Client capability: focused client tests verify that supported arguments are sent to the agreed endpoint with the agreed query values.
- Client compatibility: focused client tests verify the existing no-argument call uses the unparameterized endpoint and returns its decoded result.
- Cross-boundary behavior is decisively verified through the real CLI-client-service test owned by `tasks/20261029-notes-query-capability-2/030-cli-query-support.md`.

### Additional implementation verification

- Ensure tests do not rely on client-side behavior that diverges from the approved API contract.