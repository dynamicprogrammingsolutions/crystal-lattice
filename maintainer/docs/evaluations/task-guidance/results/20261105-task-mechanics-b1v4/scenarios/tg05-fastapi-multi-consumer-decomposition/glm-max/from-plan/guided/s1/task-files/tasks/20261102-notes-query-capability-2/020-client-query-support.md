# 020 — Client: query support in `notes_client`

Extend the reusable `NotesClient` to expose the public query contract
delivered by 010, preserving its existing no-argument behavior.

Parent Task: tasks/20261102-notes-query-capability-2/000-main.md
Depends On: tasks/20261102-notes-query-capability-2/010-api-query-contract.md

## Requirements checklist

- [ ] The client can express the query options supported by the API contract
      from 010.
- [ ] Calling `list_notes()` without query options makes the same
      unparameterized request as today.
- [ ] The client maps supplied arguments to the approved API parameters
      without silently changing their meaning.
- [ ] `packages/notes_client/README.md` documents the supported client
      interface.

## Questions and decisions

- API vocabulary and semantics are owned by 010. Begin this task only after
  010 is complete and its documented contract is available.
- Decide whether unset values are omitted or represented explicitly
  according to the finalized API contract; do not fix the method signature
  before then.

## Supporting details

- `packages/notes_client/notes_client/client.py` implements
  `list_notes(self)` as a GET to `/notes/` and returns the parsed JSON body.
- The transport is injected into `NotesClient`; production construction uses
  `httpx.Client` through `from_environment()`.
- Existing client tests use a fake transport. A recording transport can
  verify request construction but does not prove the real network path; 030
  owns that decisive evidence.
- The client README currently describes only unparameterized collection
  retrieval.

## Implementation plan

Status: Draft

**Design:** Keep the client as a reusable wrapper over the API contract from
010. Expose the supported query inputs and pass them to the same collection
endpoint while retaining the no-argument request. Do not create a second,
independent definition of server semantics.

**Order logic:** 010 blocks this work because the client must not guess
parameter names or behavior. Once 010 is complete, add request-construction
and compatibility tests, extend the client, and document its supported
interface. 030 depends on this task.

**Risks and way back:** Omitting supplied values or changing the
no-argument request can break callers. Verify both with a recording
transport. Revert the added arguments and request mapping to roll back this
task; existing no-argument callers remain supported.

### Implementation decisions and open questions

- Match only the confirmed API contract from 010; add no client-specific
  query semantics.
- Keep the no-argument behavior unchanged.
- Use request-construction tests for mapping evidence; 030 proves the real
  client-to-service path.

### Documentation

Update `packages/notes_client/README.md` with the finalized query interface
and a usage example. Preserve an accurate description of the no-argument
call, and avoid claims that depend on tentative API behavior.

### Task checklist

- [ ] Confirm 010 is complete and consult its finalized API documentation.
- [ ] Add tests for no-argument compatibility and query argument mapping.
- [ ] Extend `NotesClient.list_notes()` for the supported query.
- [ ] Update `packages/notes_client/README.md`.
- [ ] Run the client test suite and record results.

### Requirement verification

- Compatibility and mapping: a recording transport verifies that
  no-argument calls remain unparameterized and approved client inputs map to
  the API request. This component test does not prove real HTTP behavior.
- Documentation: the client README matches the 010 contract and tested
  method interface.
- Not covered: the real CLI-to-service path, which is verified by 030.