# Client: optional query parameters on `list_notes()`

Expose the approved notes-query contract on
`notes_client.NotesClient.list_notes()` through optional parameters that are
forwarded to the service as query parameters, preserving the no-argument
call exactly, and update the package README in the same change.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/010-api-query-endpoint.md

## Requirements checklist

- [ ] `NotesClient.list_notes()` accepts optional keyword-only parameters mirroring the approved parent contract and forwards them as query parameters on `GET /notes/`.
- [ ] Unset parameters are omitted from the outgoing request entirely (no empty or `None` values sent).
- [ ] A no-argument call sends the same request as today and returns the parsed collection unchanged.
- [ ] `packages/notes_client/README.md` documents the new optional parameters and the unchanged no-argument behavior, updated in the same change as the code.
- [ ] Automated evidence shows the forwarded parameters on the outgoing request and confirms the no-argument request is unchanged.

## Supporting details

- Current client (`packages/notes_client/notes_client/client.py`):
  `NotesClient(transport)`; `from_environment()` builds a real
  `httpx.Client` with base URL from `NOTES_API_URL` (default
  `http://127.0.0.1:8000`); `list_notes()` is
  `transport.get("/notes/").json()` with no parameters.
- Package tests (`packages/notes_client/tests/`) inject a hand-rolled
  transport stub whose `get(self, path, **kwargs)` returns an empty list;
  the `**kwargs` signature already tolerates a new `params` argument, and
  nothing currently asserts on outgoing requests — new tests need a
  recording transport that captures the prepared httpx request.
- This package is independently maintained (`notes-client` 0.1.0, sole
  dependency `httpx`) and is a separate compatibility boundary from the
  service and CLI.
- The contract source of truth is the parent task's approved decisions;
  this subtask adds no semantics of its own.

## Implementation plan

Status: Draft

### Design

Change the signature to
`list_notes(self, *, limit=None, offset=None, sort=None, q=None)`
(keyword-only so existing positional callers are unaffected), build a params
dict from the provided values omitting any that are `None`, and call
`self.transport.get("/notes/", params=params).json()`.

Parameter-to-query-string serialization stays with httpx: because the
recording transport receives the prepared request, tests assert on the real
serialized query string rather than re-implementing httpx behavior. Values
are forwarded verbatim — validation and defaults remain the service's
responsibility, keeping one authoritative contract owner.

Compatibility: the no-argument call issues the same request as before and
returns the same parsed list. Rollback is reverting this subtask's commit.

Risks: custom out-of-tree transports that do not accept a `params` keyword
would break; the in-tree stub already tolerates it and external transports
are outside this repository's control (noted in the README only if the
approved documentation scope includes transport expectations).

### Implementation decisions and open questions

- Resolved locally: keyword-only parameters; unset values omitted rather
  than sent as empty strings; no client-side validation or defaulting.
- Open (gated on parent contract approval): the parameter names forwarded
  to the service; nothing is implemented before they are settled.

### Documentation

- `packages/notes_client/README.md`: replace the "currently returns the
  unparameterized collection" phrasing with the supported optional
  parameters and a statement that calling without arguments behaves exactly
  as before. Update in the same reviewed change as the code; no new pages.

### Task checklist

- [ ] Confirm the parent contract decisions are approved and recorded.
- [ ] Extend `list_notes` with the keyword-only parameters and params forwarding in `packages/notes_client/notes_client/client.py`.
- [ ] Add tests in `packages/notes_client/tests/test_client.py` using a recording transport: each parameter appears correctly in the prepared request's query string; unset parameters are absent; a no-argument call sends no query string and returns the parsed body.
- [ ] Update `packages/notes_client/README.md`.
- [ ] Run the `packages/notes_client` test suite and confirm existing tests still pass.

### Requirement verification

- Checklist requirements are verified by the recording-transport component
  tests in `packages/notes_client/tests/test_client.py`: the smallest
  reliable evidence at the package's public boundary, exercising real httpx
  query serialization with only the server stubbed out. The stub does not
  supply or bypass the claimed behavior — the behavior claimed here (the
  client sends these parameters) is exactly what the recorded prepared
  request shows.
- Deliberately not covered here: a live server inside this package's suite —
  the package does not depend on the service in tree. Contract conformance
  (the service accepts and honors these parameters) is proven by `010`'s
  API tests, and the real client-to-service path is proven once by
  `tasks/20261105-notes-query-capability/030-cli-query-options.md`'s
  end-to-end check through this real client.
