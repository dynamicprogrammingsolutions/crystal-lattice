# Client: expose notes-query options

Expose the approved notes-query capability through the reusable Python
client, forwarding options to the service while preserving the current
no-argument call. Update the client README.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/010-api-query-endpoint.md

## Requirements checklist

- [ ] `NotesClient.list_notes()` accepts optional inputs that represent the
  approved API query contract and forwards them to `GET /notes/`.
- [ ] Omitted options do not alter the existing no-argument request or the
  returned decoded collection.
- [ ] Client tests prove query forwarding and no-argument compatibility.
- [ ] `packages/notes_client/README.md` documents the supported interface.

## Supporting details

- `packages/notes_client/notes_client/client.py` defines
  `NotesClient.list_notes()` and uses `httpx` for transport.
- `from_environment()` constructs an HTTP client using `NOTES_API_URL` or
  the current localhost default.
- Existing client tests use a lightweight transport stub and do not currently
  assert on query parameters.

## Implementation plan

Status: Draft

### Design

Add an optional client interface that mirrors the approved HTTP query
contract and forwards the chosen values to the service. Keep validation and
query semantics owned by the service; omit unset options so the existing
no-argument invocation remains unparameterized. The exact method signature
must follow the parent contract and any approved consumer-interface decision.

### Order logic

Begin only after `010` has implemented and tested the approved API contract.
Then add focused client request-forwarding and compatibility tests, update
the package README, and run the package suite. This keeps the client from
depending on an unsettled or unimplemented request contract; `030` follows
this task.

### Risks and the way back

- Divergence between client argument names and HTTP query names can make the
  advertised capability unusable; derive the interface from the recorded
  contract and assert the outgoing request.
- Passing empty/default values when omitted could change the unparameterized
  behavior; test that absent options produce the current request.
- This is an additive package change; reverting the client change restores
  current behavior without affecting service data.

### Implementation decisions and open questions

- Method parameter names and call signature follow the parent-approved
  contract; do not establish a competing client-side contract here.
- Resolve local serialization/test choices without changing service
  semantics.

### Documentation

- Update `packages/notes_client/README.md` in the same change as the client
  implementation.
- Do not add a documentation page for this API.

### Task checklist

- [ ] Confirm `010` is complete and parent contract decisions are recorded.
- [ ] Implement optional query forwarding in `NotesClient.list_notes()`.
- [ ] Add tests for outgoing query parameters and the unchanged no-argument
  request/result.
- [ ] Update the client README.
- [ ] Run the client test suite and record the result.

### Requirement verification

- Use client tests that inspect the request produced by the real `httpx`
  request-building path and verify the decoded result and no-argument call.
  The service may be stubbed at this package boundary; actual acceptance and
  combined API/client/CLI behavior are verified by `010` and the decisive
  production-path check in `030`.
