# Reusable Python Client Notes Query

Expose the approved notes-query contract through the reusable Python client.

Parent Task: `tasks/20261105-notes-query-capability/000-main.md`

Depends On: `tasks/20261105-notes-query-capability/010-api-contract.md`

## Requirements checklist

- [ ] `NotesClient.list_notes()` supports the API's approved pagination, sorting, and optional text-filter parameters.
- [ ] Calling `NotesClient.list_notes()` without arguments preserves its current behavior.
- [ ] Client documentation describes the supported query capability consistently with the public API contract.

## Supporting details

- The package currently contains an `httpx.Client` wrapper and `list_notes()` performs `GET /notes/` without query parameters, returning decoded JSON.
- The package README states that the unparameterized collection is returned.
- This package is independently maintained and therefore has a distinct compatibility boundary from the service and CLI.

## Implementation plan

Status: Draft

After the API contract is decided and implemented, add optional client arguments that serialize to the approved HTTP query parameters without changing the no-argument call. Keep HTTP request/response handling in this package rather than reproducing it in the CLI. Add client tests for parameter forwarding and no-argument compatibility, and update the package README.

This work depends on the API contract so the package cannot accidentally publish a conflicting interface. If client compatibility regresses, revert the optional argument changes while retaining the already-established API contract.

### Implementation decisions and open questions

- The client argument names and types must correspond to the approved API contract in `tasks/20261105-notes-query-capability/010-api-contract.md`.
- No separate client-specific query semantics are approved.

### Documentation

Update `packages/notes_client/README.md` to document the supported arguments and behavior once they are implemented.

### Task checklist

- [ ] Add optional client query arguments matching the approved HTTP contract.
- [ ] Test argument forwarding and no-argument compatibility.
- [ ] Update package README.

### Requirement verification

- Requirement 1: Client tests verify arguments are sent as the approved HTTP query parameters and returned data is exposed as specified. This does not prove service route behavior; the API task owns that evidence.
- Requirement 2: Client test calls `list_notes()` without arguments and verifies the existing unparameterized request/result behavior.
- Requirement 3: Review the package README against the implemented client and approved API contract.

### Additional implementation verification

Run the focused client test suite and report whether it collects and exits cleanly.