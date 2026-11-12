# Define and implement the public notes-query contract

Add bounded pagination, stable sorting, and optional text filtering to the public notes collection route, preserving its existing unparameterized behavior.

Parent Task: tasks/20261029-notes-query-capability-2/000-main.md

## Requirements checklist

- [ ] Define and document the public API query contract before dependent consumers rely on it.
- [ ] Support bounded pagination, stable sorting, and optional text filtering according to the agreed contract.
- [ ] Preserve the current response behavior for `GET /notes/` with no query parameters.

## Open questions

- **Requirement questions:** Which pagination parameters and semantics, defaults, and maximum page size are required?
- **Requirement questions:** Which sort fields and directions are supported, what is the default order, and what tie-break behavior guarantees stable results?
- **Requirement questions:** Which note fields are filtered, with what matching semantics?
- **Requirement questions:** What response shape and metadata, if any, apply when query parameters are supplied?

## Supporting details

- **Facts:** The route delegates collection retrieval to `crud.get_all()`, which currently selects all notes without explicit ordering.
- **Facts:** The existing route test checks only that an unparameterized request returns a list. The test app uses the real FastAPI app and its configured database.
- **Recommendation (unapproved):** Offset and bounded page size, ID-ascending default order with an ID tie-breaker, and case-insensitive substring matching over title and description are possible choices; none is settled.

## Execution plan
Status: Draft

The API route and service query logic own the public contract. Resolve query names, bounds, defaults, sorting stability, filtering semantics, and parameterized response shape before implementation. Apply filtering, ordering, and pagination in the database query path so the service returns only the requested page, rather than retrieving all records and slicing in application code. The no-parameter request must continue to return the existing JSON array of all notes.

Add route-level coverage that exercises the real FastAPI route and database path with controlled notes. Cover accepted and invalid bounds, ordering and tie behavior, filter matching, parameterized response shape, and unparameterized compatibility according to the agreed contract. Update the root README with only the now-supported API behavior. This deliverable precedes client and CLI work.

### Implementation decisions and open questions

- The requirement questions above block finalizing the contract; obtain answers before making the query semantics a consumer dependency.
- Query names, parameterized response shape, validation behavior, and defaults remain intentionally unspecified in this draft.
- Any test data isolation approach must exercise the real route and database query path.

### Documentation

- Update the root README, currently describing the collection route as returning every note, to document the implemented API query contract and preserved unparameterized behavior.
- Do not document proposed, unimplemented behavior as current guidance.

### Task checklist

- [ ] Resolve API contract questions and record the approved names, bounds, defaults, sorting, filtering, and response shape.
- [ ] Implement the agreed contract in the API and database query path.
- [ ] Add route-level tests for query behavior and unparameterized compatibility.
- [ ] Update the root README to match supported behavior.

### Requirement verification

- API contract and capability: route-level integration tests against the actual FastAPI application and database cover pagination bounds, stable ordering, optional filtering, and the agreed parameterized response shape.
- API compatibility: a route-level test confirms a request with no query parameters still returns the existing all-notes JSON array.

### Additional implementation verification

- Confirm database-backed test setup is isolated and repeatable; the current service uses a file-backed SQLite URL.