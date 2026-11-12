# 020 — Client: query support in `notes_client`

Extend `NotesClient` to expose the public query contract delivered by 010,
preserving its existing no-argument behavior.

Parent Task: tasks/20261102-notes-query-capability-3/000-main.md
Depends On: tasks/20261102-notes-query-capability-3/010-api-query-contract.md

## Requirements checklist

- [ ] The client can express query options supported by the API contract.
- [ ] `list_notes()` without query options makes the same unparameterized
      request as today.
- [ ] Client arguments map to approved API parameters without changing their
      meaning.
- [ ] `packages/notes_client/README.md` documents the supported interface.

## Questions and decisions

- API vocabulary and semantics are owned by 010; start only after its
  documented contract is available.
- Decide whether unset values are omitted or explicitly represented according
  to the finalized API contract; do not fix a signature before that.

## Supporting details

- `packages/notes_client/notes_client/client.py` implements
  `list_notes(self)` as a GET to `/notes/` and returns parsed JSON.
- The transport is injected; production construction uses `httpx.Client`
  through `from_environment()`.
- Existing tests use a fake transport. A recording transport can verify
  request construction but does not prove the real network path; 030 owns
  that evidence.

## Implementation plan

Status: Draft

**Design:** Keep the client as a reusable wrapper over the API contract from
010. Expose supported query inputs and pass them to the same collection
endpoint while retaining the no-argument request. Do not duplicate server
validation or semantics.

**Order logic:** 010 blocks this task because names and behavior must not be
guessed. After 010, test request construction and compatibility, extend the
client, and update its documentation. 030 depends on this task.

**Risks and way back:** Missing supplied values or changing the no-argument
request can break callers. Verify both with a recording transport. Revert the
added arguments and mapping to roll back this boundary.

### Implementation decisions and open questions

- Match only the confirmed API contract from 010.
- Keep no-argument behavior unchanged.
- Use request-construction tests for mapping; 030 proves the real service path.

### Documentation

Update `packages/notes_client/README.md` with the finalized interface and an
example. Keep the no-argument behavior accurate and avoid tentative claims.

### Task checklist

- [ ] Confirm 010 is complete and consult its finalized API documentation.
- [ ] Test no-argument compatibility and query argument mapping.
- [ ] Extend `NotesClient.list_notes()` for the supported query.
- [ ] Update the client README.
- [ ] Run client tests and record results.

### Requirement verification

- A recording transport verifies unchanged no-argument behavior and mapping
  of approved inputs. It does not prove real HTTP behavior.
- The client README matches the finalized API contract and method interface.
- The real CLI-to-service path is verified by 030.