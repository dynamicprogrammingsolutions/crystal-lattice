# 020 — Client package: query parameters on `list_notes()`

Expose the notes-query capability on `NotesClient.list_notes()` in the
reusable `notes-client` package through optional parameters forwarded to the
service, preserving today's no-argument behavior, with component tests and
the client README updated in the same change.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md —
per main-file R6, the client implements against the contract only after it is
approved and running on the service.

## Requirements checklist

- [ ] C1 (main R5, support) — `list_notes()` accepts optional parameters for
      pagination, sorting, and filtering and forwards them as the API's query
      string, exactly as the approved contract defines them.
- [ ] C2 (main R5, preservation) — A call with no arguments sends a request
      carrying no query parameters and returns today's parsed result.
- [ ] C3 (main R8, client part) — The client package README describes the new
      parameters as supported behavior in the same change as the code.

## Questions and decisions

- Main-task Q5 in
  `tasks/20261105-notes-query-capability/000-main.md` is unresolved. The
  client names and mappings must follow the approved contract from subtask
  `tasks/20261105-notes-query-capability/010-api-query-contract.md`.

## Supporting details

- `NotesClient.list_notes()` currently calls
  `self.transport.get("/notes/").json()` with no query parameters or status
  check (`packages/notes_client/notes_client/client.py`).
- The existing client test uses a fake transport; its `get` method accepts
  keyword arguments (`packages/notes_client/tests/conftest.py`).
- The client README currently describes only the unparameterized collection.

## Implementation plan

Status: Draft

Design. One additive change to the client's public method; no new classes or
modules.

- Signature: `list_notes(self, *, limit=None, offset=None, sort=None,
  q=None)` — keyword-only arguments mirror the wire names per main-file Q5.
  Keyword-only keeps call sites explicit and makes future additions
  non-breaking; this is an additive change to the package's public API.
- Request building: a params dict is assembled from the non-`None` values and
  passed to the existing `self.transport.get("/notes/", params=...)`. Unset
  parameters are omitted from the request entirely, so the no-argument call
  produces the same request as today — that is what preserves C2.
- The client encodes and forwards parameters; it does not re-validate bounds
  or sort fields. The service owns contract validation (subtask 010), and
  duplicating it here would let the two boundaries drift apart.

Order logic. Started only after 010 is implemented and its contract answers
are recorded, because every parameter name and semantic here is a mirror of
the service contract. Implementation, then component tests, then README in
the same change. The task can stop safely after any step.

Risks and the way back. The hazard is drift between client parameter names
and the approved service contract; the component tests assert the exact
outgoing query string against the contract, which catches drift at review
time. Blast radius is one method; rollback is reverting the single change set
(method, tests, README).

### Implementation decisions and open questions

- Local decision, reversible: `params` is built with a dict comprehension
  over the four fields rather than four conditionals, purely for readability.

### Documentation

`packages/notes_client/README.md` currently says `list_notes()` returns the
unparameterized collection. It is updated, in the same change, to document
the optional parameters with a short example, aimed at package consumers. No
new pages.

### Task checklist

- [ ] Confirm main-file Q5; record the approved consumer-facing names
- [ ] Extend `list_notes`
      (`packages/notes_client/notes_client/client.py`) with the keyword-only
      parameters and selective params dict
- [ ] Component tests in `packages/notes_client/tests/test_client.py` with a
      recording transport: exact query parameters for each argument,
      combinations, and the no-argument request with no query string plus
      unchanged parsed result
- [ ] Update `packages/notes_client/README.md`
- [ ] Run `python -m pytest packages/notes_client/tests` and confirm the
      intended tests collect and exit cleanly

### Requirement verification

- C1 — Component tests with a recording transport assert the exact outgoing
  query parameters for each argument and for combinations. Boundary: the
  package's public contract, which is what it puts on the wire; server-side
  semantics are not this package's claim.
- C2 — The no-argument test asserts the request URL carries no query string,
  the transport's JSON is returned unchanged, and the existing test in
  `packages/notes_client/tests/test_client.py` still passes.
- C3 — The README states the parameters in the same change set as the code.
- Deliberately not covered here: service-side query semantics (owned by 010)
  and the CLI pass-through with the real network path (owned by 030's
  decisive check).
