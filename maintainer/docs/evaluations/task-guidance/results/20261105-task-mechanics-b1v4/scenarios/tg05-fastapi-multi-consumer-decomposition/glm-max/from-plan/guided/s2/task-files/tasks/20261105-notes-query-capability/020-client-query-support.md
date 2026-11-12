# 020 — Client query support

Mirror the stabilized API query contract in the reusable `notes-client`
package: `NotesClient.list_notes()` gains optional arguments for pagination,
sorting, and text filtering while its no-argument behavior stays exactly as
today.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md

## Requirements checklist

- [ ] `list_notes()` accepts keyword-only optional `limit`, `offset`,
  `sort`, `order`, `q` (default `None`) and forwards supplied values as the
  query string of `GET /notes/`, matching the contract restated below.
- [ ] Calling `list_notes()` with no arguments sends exactly today's request
  — `GET /notes/` with no query string — and returns the same value.
- [ ] The client forwards arguments without re-validating them; the API is
  the contract authority.
- [ ] `packages/notes_client/README.md` documents the new arguments in the
  same change as the behavior.

## Questions and decisions

- No subtask-local questions. The contract is fixed by subtask 010 and
  restated here so this file is self-sufficient.

Contract restated: `limit` int 1–100 default 50; `offset` int >= 0 default
0; `sort` `id`|`title` default `id`; `order` `asc`|`desc` default `asc`; `q`
case-insensitive substring over `title` and `description`; response stays a
bare JSON array.

## Supporting details

- `NotesClient` (`packages/notes_client/notes_client/client.py`) wraps an
  injected transport; `list_notes()` currently calls
  `self.transport.get("/notes/")` and returns `.json()`. The production
  transport is a real `httpx.Client` built by `from_environment()`.
- Client tests inject a fake transport whose `get(path, **kwargs)` returns a
  stub response and captures nothing; this subtask's tests extend that
  pattern to capture path and params. That fake transport is supporting
  evidence only — the decisive product connection is proven in subtask 030.
- Package dependencies are `httpx` only; no new dependency is needed here.

## Implementation plan

Status: Draft

Steps:

1. Change the signature to `list_notes(self, *, limit=None, offset=None,
   sort=None, order=None, q=None)`.
2. Build the httpx `params` mapping from supplied values only, so `None`
   values are omitted and the no-argument request URL stays exactly
   `/notes/` with no query string.
3. Component tests with a capturing fake transport: the no-argument call
   produces path `/notes/` with empty params and returns the parsed list;
   each argument serializes under its contract name; combined arguments keep
   all supplied names and omit unsupplied ones.
4. Update `packages/notes_client/README.md` to document the optional
   arguments and their contract meaning.

### Implementation decisions and open questions

- Decision: keyword-only arguments, so positional callers cannot
  accidentally bind values to the wrong parameter.
- Decision: pass-through without client-side validation or enum pinning; the
  service remains the single contract authority and client tests assert
  serialization, not semantics.
- Open questions: none.

### Documentation

- `packages/notes_client/README.md` only; in-place update in the same
  change.

### Task checklist

- [ ] Extend `list_notes()` with keyword-only optional arguments and
  None-omitting query-string construction.
- [ ] Component tests for serialization and the unchanged no-argument
  request.
- [ ] Update `packages/notes_client/README.md`.

### Requirement verification

- No-argument preservation and argument serialization: the
  capturing-transport component tests (package API boundary, real
  `NotesClient` code path over a fake transport).
- Deliberately not covered here: live service semantics — the contract is
  proven at the API in 010 and end-to-end through the production client in
  030.
