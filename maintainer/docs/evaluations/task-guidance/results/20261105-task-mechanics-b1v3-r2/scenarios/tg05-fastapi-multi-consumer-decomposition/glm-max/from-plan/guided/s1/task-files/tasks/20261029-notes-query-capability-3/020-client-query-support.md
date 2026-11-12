# Client query support (notes-client)

Expose the approved public query contract on `NotesClient.list_notes()` as
optional arguments, preserving the current zero-argument behavior, with
component evidence and package documentation in the same change.

Parent Task: tasks/20261029-notes-query-capability-3/000-main.md

Depends On: tasks/20261029-notes-query-capability-3/010-api-query-contract.md
(the contract must be implemented at the HTTP boundary before the client
mirrors it).

## Requirements checklist

- [ ] `NotesClient.list_notes()` accepts optional arguments mirroring the
      approved HTTP contract (same parameter names/semantics) and forwards
      them as HTTP query parameters on `GET /notes/`.
- [ ] The client holds no query logic of its own; it is a thin forwarder.
- [ ] `list_notes()` with no arguments preserves current behavior: the
      unparameterized collection request, decoded JSON returned as-is.
- [ ] Component tests prove parameter forwarding and zero-argument
      compatibility.
- [ ] `packages/notes_client/README.md` documents the new arguments and the
      preserved zero-argument behavior in the same reviewed change.

## Supporting details

- Current implementation: `list_notes()` → `self.transport.get("/notes/")`
  → `.json()` (`packages/notes_client/notes_client/client.py`). Optional
  arguments should map to the httpx `params` mechanism without altering the
  no-argument request.
- Test infrastructure: `packages/notes_client/tests/conftest.py` injects a
  fake `Transport` whose `get()` accepts `**kwargs`, ignores them, and returns
  `[]`. Extend it (maintained test infrastructure) to capture the query
  parameters passed and return configurable payloads, then verify through the
  client tests that consume it.
- Evidence boundary note: fake-transport tests prove forwarding at the client
  boundary only; they do not prove the HTTP contract. That truth is proven by
  010's route-level tests and re-traversed end to end by 030's decisive
  production-path check.
- Do not change `NotesClient.__init__`, `from_environment()`, or the package
  boundary; behavior change is additive.

## Tasks

- [ ] Add optional arguments to `list_notes()` matching the approved contract.
- [ ] Extend the fake transport in `conftest.py` to capture query parameters
      and serve configurable responses.
- [ ] Add component tests: each argument forwards the expected query
      parameter; combined arguments; zero-argument call sends no parameters
      and returns the body unchanged.
- [ ] Update `packages/notes_client/README.md` in the same change.
- [ ] Run `packages/notes_client/tests`; record results.
