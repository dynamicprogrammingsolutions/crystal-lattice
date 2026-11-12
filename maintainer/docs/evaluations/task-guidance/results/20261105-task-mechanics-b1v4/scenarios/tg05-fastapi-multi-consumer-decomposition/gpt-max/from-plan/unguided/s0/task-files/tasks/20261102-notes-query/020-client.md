# Reusable Client Notes Query

Expose the approved notes-query capability through the reusable Python client while preserving its current no-argument list behavior.

Parent Task: `tasks/20261102-notes-query/000-main.md`
Depends On: `tasks/20261102-notes-query/010-api.md`

## Requirements checklist

- [ ] `NotesClient.list_notes()` exposes the query options supported by the settled API contract.
- [ ] Calling `list_notes()` without arguments retains current request and result behavior.
- [ ] Client documentation describes the supported query interface.

## Questions and decisions

- The API contract in `tasks/20261102-notes-query/000-main.md` must be approved before choosing client argument names, defaults, or response expectations.

## Supporting details

- Client implementation is in `packages/notes_client/notes_client/client.py`.
- `list_notes()` currently issues `GET /notes/` without query parameters and returns decoded JSON.
- Client tests are in `packages/notes_client/tests/test_client.py`; the package’s maintained README is `packages/notes_client/README.md`.

## Implementation plan

Status: Draft

After the API contract and API implementation are verified, add optional arguments to the existing client method and forward them as HTTP query parameters using the existing transport. Preserve the no-argument invocation and decoded result behavior. Test query forwarding and compatibility at the HTTP client boundary, then document the public Python method in the client README.

The API dependency prevents the client from hard-coding a competing contract. This subtask proves the reusable client interface and request construction, but not service semantics or the full CLI path.

### Implementation decisions and open questions

Argument names, defaults, accepted values, and behavior for optional/empty values follow the approved API contract and remain open until it is settled.

### Documentation

Update `packages/notes_client/README.md` to describe the implemented `list_notes()` query arguments and preserve the documented no-argument usage.

### Task checklist

- [ ] Confirm API contract and API subtask completion.
- [ ] Extend `NotesClient.list_notes()` and forward query options.
- [ ] Test query forwarding and no-argument compatibility.
- [ ] Update and verify the client README.

### Requirement verification

Test the actual reusable client request against an HTTP boundary, asserting encoded query parameters and unchanged no-argument behavior/result. This does not prove that the service applies those parameters or that the CLI uses the production client.

### Additional implementation verification

Run the focused client test suite and record its result.
