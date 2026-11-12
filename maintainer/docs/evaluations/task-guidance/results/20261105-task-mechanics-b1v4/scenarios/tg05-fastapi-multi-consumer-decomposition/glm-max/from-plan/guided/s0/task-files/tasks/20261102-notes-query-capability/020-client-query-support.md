# 020 — Client: query support in `notes_client`

Extend `NotesClient.list_notes()` with optional query arguments that map 1:1
to the API contract delivered by 010, preserving the current no-argument
behavior. The client remains a thin pass-through; the service stays the
contract validator.

Parent Task: tasks/20261102-notes-query-capability/000-main.md
Depends On: tasks/20261102-notes-query-capability/010-api-query-contract.md

## Requirements checklist

- [ ] `NotesClient.list_notes()` called with no arguments issues the same
      request as today (`GET /notes/` with no query string) and returns the
      parsed JSON body.
- [ ] Optional keyword arguments `limit`, `offset`, `sort`, `order`, and `q`
      are sent as the corresponding query parameters on the same request path.
- [ ] Arguments left unset are omitted from the request entirely (no empty or
      default values are sent).
- [ ] The client adds no validation or transformation beyond pass-through;
      contract violations surface as service 422 responses.
- [ ] `packages/notes_client/README.md` documents the new arguments with an
      example, in the same change.

## Questions and decisions

None open. Dependency: work starts only after 010 completes, so the encoded
contract is the implemented, documented one.

## Supporting details

- Current implementation: `list_notes(self)` returns
  `self.transport.get("/notes/").json()`; the transport is injected
  (`httpx.Client` in production via `from_environment()`).
- The existing test fixture transport
  (`packages/notes_client/tests/conftest.py`) accepts `**kwargs` and returns
  an empty list, so it already tolerates parameterized calls; serialization
  tests need a transport that records the request (a small test-local fake).
- These component tests prove request construction only. The production
  client-to-service path over real HTTP is proven once in 030; this subtask
  must not claim network-level evidence.
- Contract names and ranges are owned by 010 and its README section; the
  client does not restate them in code.

## Implementation plan

Status: Draft

Design: change the signature to
`list_notes(self, *, limit=None, offset=None, sort=None, order=None, q=None)`;
build a params dict from the provided arguments only and pass it to the
transport call; keep the path `/notes/`. Keyword-only arguments prevent
positional misuse and keep every existing call site compatible. No new
dependencies; `list_notes()` behavior is unchanged.

Order of work: recording-transport test asserting the no-argument request
carries no query string, then the signature and params change, then
per-argument serialization tests, then the README.

Risks: sending an empty-but-present query string or `None` values would change
the no-argument request — avoided by filtering unset arguments and pinned by
the regression test. Rollback: revert the signature and params construction;
the method stays call-compatible either way.

### Implementation decisions and open questions

- Keyword-only arguments with `None` defaults; `None` means "not sent".
- No client-side range or choice validation: the service is the single
  contract owner, and a client-side copy of the bounds could drift; the
  exercised combination is covered by 030's end-to-end test.
- Open question: none.

### Documentation

Update `packages/notes_client/README.md`: document the five optional keyword
arguments, their mapping to the API parameters, and one short example; keep
the existing statement that `list_notes()` returns the collection when called
without arguments.

### Task checklist

- [ ] Add a recording test transport and a regression test: `list_notes()`
      requests `/notes/` with no query parameters.
- [ ] Extend the `list_notes` signature and request construction in
      `packages/notes_client/notes_client/client.py`.
- [ ] Add serialization tests: each argument appears as the expected query
      parameter; unset arguments are absent; arguments combine in one request.
- [ ] Update `packages/notes_client/README.md`.
- [ ] Run the client suite (`PYTHONPATH=packages/notes_client python -m pytest
      packages/notes_client/tests`) and record results.

### Requirement verification

- No-argument preservation: the regression test asserting the exact request
  path with no query string.
- Pass-through mapping: serialization tests with a recording fake transport —
  component-level evidence only, deliberately not network evidence (that is
  030's decisive check).
- Documentation: the README example matches the tested serialization.
- Not covered: real HTTP behavior, timeout/retry semantics (unchanged), and
  error-response pass-through.
