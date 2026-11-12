# 020 — Client: optional query support in `NotesClient.list_notes()`

Expose the frozen notes-query contract in the reusable Python client package
while keeping the no-argument call wire-identical to today's behavior.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On: tasks/20261102-notes-query-capability/010-api-query-contract.md
(the public contract must be implemented and confirmed stable before this
package publishes query support — parent R3).

## Requirements checklist

- [ ] C1. `NotesClient.list_notes()` accepts optional keyword-only `limit`,
      `offset`, `sort`, and `q` arguments matching the decided contract and
      forwards them as the query string of `GET /notes/`.
- [ ] C2. A no-argument call is wire-identical to today: request to
      `/notes/` with no query string, returning the parsed JSON body (a
      list). Arguments that are not provided must not appear in the request.
- [ ] C3. `packages/notes_client/README.md` documents the new arguments in
      the same change as the code, and the package version is bumped.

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
  are proven at 010; real sockets are proven at 030.

## Implementation plan

Status: Draft

### Design

`list_notes(self, *, limit=None, offset=None, sort=None, q=None)` builds a
`params` dict from only the provided values and passes it as
`self.transport.get("/notes/", params=params)`. Omitting absent values is
what makes C2 hold: the no-argument call sends no query string, exactly as
today, and the return type (parsed body) is unchanged. Keyword-only
arguments prevent positional misuse as the signature grows.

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
3. Update `packages/notes_client/README.md` (C3) and bump the package
   version.
4. Run the client suite; confirm clean collection and exit.

### Risks and the way back

- Sending `params=None`-valued entries or an empty-but-present query string
  would break C2 — pinned by an explicit no-argument wire test.
- The stub-based old test would pass vacuously after the change if left
  untouched — mitigated by migrating the harness to `httpx.MockTransport` in
  the same step.
- Blast radius: one public method plus its tests and README. Rollback is
  reverting this package's commit; no service or CLI change is involved.

### Implementation decisions and open questions

- Argument names mirror the HTTP contract names (`limit`, `offset`, `sort`,
  `q`) — decided here; renaming at this boundary would diverge the client
  from the documented contract for no benefit.
- `httpx.MockTransport` replaces the hand-rolled stub — decided here; the
  stub's only consumer is this package's own tests.
- No new error behavior: the client keeps returning the parsed body and does
  not begin raising on non-2xx responses (parent Q5). Changing that is out
  of scope.

### Documentation

- `packages/notes_client/README.md` — audience is Python consumers of the
  package; document the optional arguments with a short example. No new
  pages or directories.

### Task checklist

- [ ] Implement keyword-only optional arguments and conditional `params`.
- [ ] Migrate client tests to `httpx.MockTransport` and add the forwarding
      and no-argument wire tests; suite exits cleanly.
- [ ] Update package README and bump version (C3).
- [ ] Record in Implementation notes that 010's contract was confirmed
      before this work started (R3 evidence).

### Requirement verification

- C1, C2 → the `httpx.MockTransport` tests: the client boundary's decisive
  evidence is the outgoing request (path + query string), captured from real
  httpx machinery. Evidence: suite run with clean collection and exit.
- C3 → README diff plus version bump in the same change.
- Not covered here: server handling of the parameters (010) and real
  network behavior (030's live end-to-end check owns that connection).
