# Python client: query parameters on `list_notes()`

Owns the reusable-client half of the notes-query capability: expose the contract through `NotesClient.list_notes()`, preserve no-argument behavior, and prove parameter forwarding against a real running service.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On: tasks/20261029-notes-query-capability/010-api-query-contract.md (contract must be stable before this package relies on it).

## Requirements checklist

- [ ] C1. `NotesClient.list_notes()` accepts optional parameters mirroring the approved contract (subtask 010) and forwards them to `GET /notes/` as query parameters.
- [ ] C2. A no-argument `list_notes()` call issues the same parameterless request as before this change and returns the same parsed-JSON-list shape (no envelope, no changed fields).
- [ ] C3. `packages/notes_client/README.md` documents the new parameters in the same change as the code.
- [ ] C4. Decisive evidence: an integration test runs the real client — `NotesClient.from_environment()` with `NOTES_API_URL` pointing at a real uvicorn-served app — and asserts forwarded parameters produce correctly filtered, ordered, and windowed results, and that a no-argument call matches the pre-change response for the same data.

## Supporting details

- Current client (`packages/notes_client/notes_client/client.py`): `list_notes()` does `self.transport.get("/notes/").json()`; constructor takes a transport, `from_environment()` builds `httpx.Client(base_url=os.environ.get("NOTES_API_URL", ...))`.
- Current client tests inject a fake transport returning `[]` (`packages/notes_client/tests/conftest.py`) — supporting unit evidence only; C4 must cross real HTTP. Suite needs `PYTHONPATH=packages/notes_client`; package declares `httpx` and is not installed by default.
- The service is not importable from the client package's path by default; the integration test harness must run the server from the repository root with `PYTHONPATH=src` (service dependency set is in the root `pyproject.toml`).
- Unset parameters must be omitted from the query string entirely so the no-argument request stays byte-equivalent to today's (C2); `httpx` omits `None` params.

## Execution plan

Status: Draft

After 010 records the approved contract, extend `list_notes()` with optional keyword arguments matching its parameters and forward only supplied values as HTTP query parameters. Keep the existing fake-transport unit test style as supporting evidence (a recording stub asserting unset parameters are omitted and supplied parameters are serialized). Add the C4 integration test: a session-scoped fixture starts `uvicorn` on a free port with the real app (`PYTHONPATH=src`), seeds notes through the API, then drives `NotesClient.from_environment()` with `NOTES_API_URL` set — asserting the approved filtering, ordering, and pagination behavior plus the unchanged no-argument response. Update the package README.

### Implementation decisions and open questions

- Parameter forwarding is a thin pass-through: no client-side validation or clamping of contract values. The service owns the contract and its 422 behavior; duplicating validation in the client would risk divergence. Client tests assert pass-through, not re-validation.

### Documentation

- `packages/notes_client/README.md`: document the optional `list_notes()` parameters, their defaults/limits as inherited from the service contract, and that omitted arguments preserve the parameterless request.

### Task checklist

- [ ] Extend `list_notes()` signature and parameter forwarding
- [ ] Supporting unit test with recording stub (unset params omitted, set params serialized)
- [ ] Integration test per C4 against real uvicorn-served app
- [ ] Update `packages/notes_client/README.md`
- [ ] Run the client suite (`PYTHONPATH=packages/notes_client python -m pytest packages/notes_client/tests`) and confirm clean pass

### Requirement verification

- C1/C2 → recording-stub unit test plus C4's no-argument assertion at the real boundary (no query string, identical parsed shape).
- C4 → the integration test described above; it traverses the real httpx client and real server, not a stub transport. The full CLI-to-service production path is separately owned by 030; this subtask owns the client-to-service connection.

### Additional implementation verification

- Confirm the existing `test_list_notes` still passes unchanged (regression evidence for the default path).
