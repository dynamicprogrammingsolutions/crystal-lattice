# 020 — Client: optional query support in `NotesClient.list_notes()`

Expose the frozen notes-query contract in the reusable Python client package
while keeping the no-argument call wire-identical to today's behavior.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On: tasks/20261102-notes-query-capability/010-api-query-contract.md
  (the public contract must be implemented and confirmed stable before this
  package publishes query support — R3 in
  `tasks/20261102-notes-query-capability/000-main.md`).

## Requirements checklist

- [ ] C1. `NotesClient.list_notes()` accepts optional arguments corresponding
      to the approved query contract and forwards them as query parameters of
      `GET /notes/`.
- [ ] C2. A no-argument call is wire-identical to today: request to
      `/notes/` with no query string, returning the parsed JSON body (a
      list). Arguments that are not provided must not appear in the request.

## Questions and decisions

- The client argument names and semantics depend on the approved API
  contract (Q1–Q4 in
  `tasks/20261102-notes-query-capability/000-main.md`). This work cannot
  begin until
  `tasks/20261102-notes-query-capability/010-api-query-contract.md` has
  recorded the approved contract.

## Supporting details

- `NotesClient` wraps any transport exposing `.get(path, **kwargs)`;
  `list_notes()` currently calls `self.transport.get("/notes/")` with no
  parameters and returns `.json()`
  (`packages/notes_client/notes_client/client.py:22-23`).
- Package is independently maintained: own `pyproject.toml` (dependency:
  `httpx`), README, and tests
  (`packages/notes_client/tests/`).
- Current test harness (`packages/notes_client/tests/conftest.py`) is a
  hand-rolled `Transport` stub that ignores arguments. It is maintained test
  infrastructure: it must be updated through a real consumer rather than
  left passing vacuously. Prefer `httpx.MockTransport`, which exercises the
  real httpx request construction and query-string encoding while staying
  offline.
- What this boundary owns: request construction only. Server-side semantics
  are proven by
  `tasks/20261102-notes-query-capability/010-api-query-contract.md`; real
  sockets are proven by
  `tasks/20261102-notes-query-capability/030-cli-query-options.md`.

## Implementation plan

Status: Draft

### Design

After
`tasks/20261102-notes-query-capability/010-api-query-contract.md` freezes
the public contract, add corresponding optional arguments to
`list_notes()` and forward only supplied values as request parameters. The
no-argument call must continue to send `GET /notes/` with no query string and
return the parsed body unchanged (C2). The client owns request construction,
not service-side query semantics.

The real `httpx.Client` used by `from_environment()` encodes `params`
natively, so no client-side encoding code is written.

### Ordered steps

1. Extend `list_notes()` per the design above.
2. Update the client tests to use an `httpx.MockTransport` handler that
   captures the outgoing request: assert each parameter forwards with the
   decided name and encoding, assert combinations forward together, assert
   absent arguments produce no query string (C2), and assert the parsed
   body is returned unchanged. Update the shared `client` fixture through
   these tests (harness-as-infrastructure rule).
3. Update `packages/notes_client/README.md` with the approved arguments and
   an example.
4. Run the client suite; confirm clean collection and exit.

### Risks and the way back

- Sending `params=None`-valued entries or an empty-but-present query string
  would break C2 — pinned by an explicit no-argument wire test.
- The stub-based old test would pass vacuously after the change if left
  untouched — mitigated by migrating the harness to `httpx.MockTransport` in
  the same step.
- Blast radius: one public method plus its tests and README. Reverting this
  boundary restores the prior package; no service or CLI change is involved.

### Implementation decisions and open questions

- Client argument names follow the approved HTTP contract.
- `httpx.MockTransport` replaces the hand-rolled stub — decided here; the
  stub's only consumer is this package's own tests.
- No client error behavior is added unless required by the approved contract.
  Any such change is reviewed as part of contract approval.

### Documentation

- `packages/notes_client/README.md` — audience is Python consumers of the
  package; document the optional arguments with a short example. No new
  pages or directories.

### Task checklist

- [ ] Implement optional arguments and conditional `params`.
- [ ] Migrate client tests to `httpx.MockTransport` and add the forwarding
      and no-argument wire tests; suite exits cleanly.
- [ ] Update package README.
- [ ] Record in Implementation notes that the contract in
      `tasks/20261102-notes-query-capability/010-api-query-contract.md` was
      confirmed before this work started (R3 evidence).

### Requirement verification

- C1, C2 → the `httpx.MockTransport` tests: the client boundary's decisive
  evidence is the outgoing request (path + query string), captured from real
  httpx machinery. Evidence: suite run with clean collection and exit.
- Not covered here: server handling of the parameters (API child) and real
  network behavior (the live end-to-end check in
  `tasks/20261102-notes-query-capability/030-cli-query-options.md` owns that
  connection).
