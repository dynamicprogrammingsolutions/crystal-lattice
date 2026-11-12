# Reusable client query support

Extend `NotesClient.list_notes()` with the approved query parameters as
optional keyword arguments while preserving the no-argument call's current
request, with serialization evidence and the client README updated in the
same change.

Parent Task: tasks/20261102-notes-query-capability-4/000-main.md

Depends On: tasks/20261102-notes-query-capability-4/010-api-query-contract.md

The dependency is the parent's contract-before-consumer requirement: this
subtask serializes a contract that 010 has already implemented and
route-verified; it must not start by re-deciding contract details.

## Requirements checklist

- [ ] `NotesClient.list_notes()` accepts keyword-only optional `limit`,
      `offset`, `sort`, `order`, and `q`, passed through to the service as
      query parameters (the service remains the validator; the client adds
      no duplicate validation).
- [ ] Parameters left as `None` are absent from the emitted query string.
- [ ] A no-argument call issues exactly the current request:
      `GET /notes/` with no query string, returning the parsed JSON body.
- [ ] Client component tests prove: the no-argument request is
      unparameterized (regression), each parameter is serialized to the
      correct query string, and combined parameters serialize together.
- [ ] The client README describes the optional parameters and the unchanged
      no-argument behavior, updated in the same reviewed change as the code.

## Questions and decisions

- None at this level; parameter semantics are fixed by subtask 010 and the
  parent contract. Local choices reserved here: keyword-only signature to
  keep call sites explicit, and pass-through without client-side validation
  so the service stays the single point of contract enforcement.

## Supporting details

- `packages/notes_client/notes_client/client.py`: `list_notes()` currently
  returns `self.transport.get("/notes/").json()`; `from_environment()`
  builds a real `httpx.Client` with `base_url` from `NOTES_API_URL`
  (default `http://127.0.0.1:8000`). Pass query values via the httpx
  `params=` argument so serialization is httpx's, not hand-built strings.
- `packages/notes_client/tests/conftest.py` injects a fake `Transport`
  whose `.get(path, **kwargs)` returns an empty JSON body and records
  nothing; extend it to capture the request path and kwargs so tests can
  assert the emitted request. This fake is maintained test infrastructure —
  keep it minimal and verify it through the client tests that consume it.
- Client suite baseline: 1 passed (`test_list_notes` asserts a list is
  returned); keep it green.
- `packages/notes_client/README.md` currently reads "`list_notes()`
  currently returns the unparameterized collection." — that is the claim to
  update.
- The client suite is mock-transport based by design; wire-truth for the
  parameters is pinned by the decisive end-to-end check in subtask 030, so
  component evidence here does not need a live service.

## Implementation plan

Status: Draft

Approach: widen `list_notes` to `list_notes(self, *, limit=None,
offset=None, sort=None, order=None, q=None)`; build a `params` mapping from
the non-`None` values and pass it to `transport.get("/notes/", params=...)`
(omitting the argument entirely when empty, so the no-argument request is
byte-identical to today's). The transport seam already forwards `**kwargs`,
so no transport interface change is required.

Ordered steps:

1. Confirm subtask 010's route tests exist and pass (contract stable).
2. Extend the fake transport in the client conftest to record the emitted
   path and query parameters.
3. Widen `list_notes` as described.
4. Add the component tests from the requirements checklist, keeping
   `test_list_notes` green.
5. Update the client README.

Risks and rollback: additive optional parameters on one method; the only
compatibility hazard is accidentally parameterizing the no-argument request,
guarded by the regression test. A revert restores the current client
exactly. No persisted data or schema impact.

Order logic: strictly after 010 so the serialization target is an
implemented, verified contract rather than a draft; before 030, which needs
the client parameters for the end-to-end path. Stops safely at any step.

### Implementation decisions and open questions

- Keyword-only parameters; `None` means "omit from the query string" (so
  callers cannot accidentally send empty strings).
- No client-side range/enum validation — the service is the single
  validator; the client forwards and surfaces service errors.
- Open questions: none.

### Documentation

- Client README paragraph describing `list_notes()` gains the optional
  parameters, their meaning, and the statement that a no-argument call
  remains the unparameterized collection request. Audience: client users.
  Updated in the same change as the client code.

### Task checklist

- [ ] Extend the fake transport to record emitted path/params.
- [ ] Widen `list_notes` with keyword-only optional parameters.
- [ ] Add serialization tests (per-parameter, combined) and the
      no-argument regression test.
- [ ] Update the client README.
- [ ] Run the client suite and confirm it collects and exits cleanly.

### Requirement verification

- Serialization and no-argument preservation: client component tests
  asserting the emitted path and query parameters against the fake
  transport — the client package's own boundary.
- Deliberately not covered here: live wire behavior against the real
  service (covered by the decisive e2e check in subtask 030) and server-side
  validation responses (owned by 010).
- Documentation: the updated client README section reviewed in the same
  change.
