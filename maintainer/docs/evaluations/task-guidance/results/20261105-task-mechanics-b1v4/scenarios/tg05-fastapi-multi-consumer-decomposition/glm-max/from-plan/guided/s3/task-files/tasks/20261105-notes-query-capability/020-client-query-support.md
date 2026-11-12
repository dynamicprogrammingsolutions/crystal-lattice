# 020 — Reusable client query support

Expose the API's stabilized query contract through the reusable
`notes-client` package while preserving the current no-argument
`list_notes()` behavior.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md

## Requirements checklist

- [ ] `NotesClient.list_notes()` can express the query options established
  by the API contract and forwards them to `GET /notes/`.
- [ ] Calling `list_notes()` without options preserves its current request
  and return behavior.
- [ ] Client behavior does not contradict or independently redefine the
  API contract.
- [ ] The client README documents the supported query usage alongside its
  implementation.

## Questions and decisions

- Parameter names and values depend on the contract established in subtask
  `tasks/20261105-notes-query-capability/010-api-query-contract.md`.
- Keep the API as validation and semantic authority; decide whether the
  client does any local input validation only if the stabilized contract
  requires it.

## Supporting details

- `NotesClient` wraps an injected transport. Its current
  `list_notes()` calls `self.transport.get("/notes/")` and returns `.json()`.
- `from_environment()` creates the production `httpx.Client`.
- Existing client tests use a fake transport; extend it to capture request
  options. The production-path connection is proved by subtask 030.
- The client package currently depends on `httpx`.

## Implementation plan

Status: Draft

After subtask 010 settles the API contract, extend the client method with
optional arguments matching that contract. Forward only options the caller
supplies so the no-argument request remains unchanged. Verify request
construction with a capturing transport, then update the package README.

Risk and rollback: client defaults or serialization could silently alter
existing requests. Verify the exact no-argument request and keep the
extension additive so the client subtask can be reverted independently.

### Implementation decisions and open questions

- Client arguments must mirror the API contract from subtask 010.
- Preserve the no-argument request exactly; do not add defaults that
  silently change its URL.
- Proposed (fixed when this Draft plan is approved): keyword-only optional
  parameters, with unset values omitted from the request so the no-argument
  URL stays byte-identical.
- Whether to validate values locally remains open until the API contract is
  settled; avoid duplicating service semantics without a demonstrated need.

### Documentation

- Update `packages/notes_client/README.md` in place with supported method
  options and usage.

### Task checklist

- [ ] Confirm the API contract from subtask 010 is implemented and verified.
- [ ] Add optional client arguments matching that contract.
- [ ] Test no-argument compatibility and supplied-option forwarding.
- [ ] Update the client README.

### Requirement verification

- Request construction and no-argument compatibility: client tests with a
  capturing transport exercise the `NotesClient` package boundary.
- This does not prove live service semantics; the API route tests in 010 and
  real production-path integration check in 030 provide that evidence.
- Documentation: review the client README against the implemented method.