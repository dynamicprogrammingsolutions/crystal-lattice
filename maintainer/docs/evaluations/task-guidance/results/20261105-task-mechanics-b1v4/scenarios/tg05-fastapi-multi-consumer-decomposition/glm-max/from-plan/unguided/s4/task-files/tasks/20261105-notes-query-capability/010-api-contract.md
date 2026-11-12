# Public API Notes Query

Define and implement the public collection-query contract that the client and CLI will consume.

Parent Task: `tasks/20261105-notes-query-capability/000-main.md`

## Requirements checklist

- [ ] `GET /notes/` supports bounded pagination, stable sorting, and optional text filtering under a decided public contract.
- [ ] Unparameterized `GET /notes/` continues returning the current JSON array.
- [ ] Public parameter names, accepted values, bounds, filtering semantics, ordering, invalid-input behavior, and parameterized response shape are decided before consumer implementation.

## Supporting details

- The collection route currently delegates to `crud.get_all()`, which selects all notes.
- Current API tests only establish a successful array response for an unparameterized collection request; they do not establish query behavior.
- The HTTP contract is the dependency boundary for both the reusable client and CLI.

## Implementation plan

Status: Draft

Implement the query contract at the collection route and database query boundary. First resolve the open contract questions listed below; do not let the client or CLI establish competing semantics. Keep the existing route behavior when no query parameters are supplied. Add route-level tests that verify the approved semantics, including stable ordering and pagination/filter combinations.

This deliverable precedes the client and CLI because it owns the public HTTP compatibility contract. Its milestone is safe to review before consumer work begins. Contract drift or a changed unparameterized response risks existing callers; preserve that response and revert query additions independently if needed.

### Implementation decisions and open questions

- Requirement questions: What are the parameter names and pagination model? What are valid bounds and invalid-input behavior? Which sort keys/directions are supported and what tie-breaker ensures stable ordering? Which text fields are matched and with what case semantics? What response shape is used when query parameters are supplied?
- Resolve these questions before implementation; no defaults are decided here.

### Documentation

Update the root README with the supported API query contract after implementation makes it current.

### Task checklist

- [ ] Decide and record the public query contract.
- [ ] Implement query behavior in the route and database query layer.
- [ ] Add focused route/API tests, including unparameterized compatibility.
- [ ] Update root README.

### Requirement verification

- Requirement 1: API tests call `GET /notes/` with approved query combinations and assert the public results, including deterministic ties. They do not prove client or CLI behavior.
- Requirement 2: An API test calls `GET /notes/` without parameters and asserts status and JSON-array response.
- Requirement 3: Review the recorded contract decisions before consumer implementation; API tests confirm the implemented route agrees with those decisions.

### Additional implementation verification

Run the focused API test suite and report whether it collects and exits cleanly.