# Expose the notes-query contract through the reusable Python client

Add the agreed query capability to `NotesClient` as optional arguments that
mirror the public contract, forward them to the service as HTTP query
parameters, and preserve the current zero-argument behavior and result
shape.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On: tasks/20261029-notes-query-capability/010-api-query-contract.md
(the public contract must be implemented and documented before this consumer
ships behavior that relies on it).

## Requirements checklist

- [ ] R4. `NotesClient` exposes the capability as optional method arguments
      whose names and semantics mirror the public contract, forwarded as
      query parameters on `GET /notes/`.
- [ ] R5. `NotesClient.list_notes()` with no arguments preserves current
      behavior: the same request as today and the same decoded-JSON result
      shape.
- [ ] Client portion of R1 and R9: the client carries no query logic of its
      own, and `packages/notes_client/README.md` documents the new arguments
      in the same change as the behavior.

## Supporting details

- `packages/notes_client/notes_client/client.py` `list_notes()` currently
  calls `self.transport.get("/notes/")` with no parameters and returns
  `.json()`. `from_environment()` builds an `httpx.Client` from
  `NOTES_API_URL` (default `http://127.0.0.1:8000`); `httpx` forwards query
  parameters via `params=`.
- The test fake transport (`packages/notes_client/tests/conftest.py`)
  accepts `**kwargs` on `get`, so tests can assert the exact query
  parameters the client constructs. Existing test
  `test_list_notes` asserts the result is a list and must keep passing.
- Evidence limitation: fake-transport tests prove the client boundary only.
  They do not prove the HTTP contract (010's API integration tests do) or
  the full production path (030's decisive check does). Keep this boundary's
  tests inexpensive and component-level.
- `packages/notes_client/README.md` currently states `list_notes()` returns
  the unparameterized collection; that sentence is the documentation to
  update.

## Execution plan

Status: Draft

Implementation:

1. Extend `list_notes()` with optional keyword arguments matching the
   contract parameter names resolved in 010. Omitted arguments must result
   in the exact current request (no behavioral drift in the zero-argument
   call).
2. Forward provided arguments as HTTP query parameters (`params=`), applying
   no additional validation or defaults beyond what the client contract
   requires — the service owns semantics, bounds, and validation.
3. Add component tests asserting the constructed query parameters for each
   argument and a regression asserting the zero-argument request is
   unchanged (path only, no query string).
4. Update `packages/notes_client/README.md` with the new arguments and the
   preserved zero-argument behavior in the same change.

Verification:

- R4 → component tests through the fake transport asserting the exact query
  parameters forwarded for representative argument combinations, including
  omission of each optional argument.
- R5 → component test asserting the zero-argument call issues the current
  request (unchanged path, no query parameters) and returns the decoded
  JSON list; the existing `test_list_notes` continues to pass.

### Implementation decisions and open questions

- No new material decisions anticipated; argument names are fixed by the
  contract from 010. If any client-side default or transformation seems
  necessary, stop and raise it — the client must not redefine service
  semantics.

### Documentation

- `packages/notes_client/README.md`: document the optional arguments, their
  mapping to the public contract, and unchanged zero-argument behavior.

### Task checklist

- [ ] Add optional contract-mirroring arguments to `list_notes()`.
- [ ] Forward arguments as query parameters; zero-argument request unchanged.
- [ ] Add client component and regression tests.
- [ ] Update `packages/notes_client/README.md`.

### Requirement verification

- R4 and R5: the fake-transport component tests described above are the
  smallest reliable evidence at the client's public boundary; the
  production connection is deliberately not re-proven here. End-to-end
  confirmation of the client's role in R1 is owned by
  `030-cli-production-path.md`.

### Additional implementation verification

- Run the `packages/notes_client/tests` suite and confirm clean collection
  and exit.
