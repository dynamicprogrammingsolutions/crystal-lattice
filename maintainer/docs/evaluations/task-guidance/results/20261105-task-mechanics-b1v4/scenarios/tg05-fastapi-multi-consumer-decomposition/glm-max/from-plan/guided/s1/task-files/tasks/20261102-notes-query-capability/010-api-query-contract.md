# 010 — API: notes query contract

Define and implement the public HTTP notes-query contract on `GET /notes/`.
This task owns the contract consumed by 020 and 030 and must complete first.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

## Requirements checklist

- [ ] The public collection endpoint supports bounded pagination, stable
      sorting, and optional text filtering according to the contract approved
      for this task.
- [ ] The contract specifies query names, accepted values, defaults, bounds,
      text-match semantics, and deterministic ordering before consumers rely
      on it.
- [ ] Requests without query parameters retain the current behavior: all
      notes are returned as a JSON array.
- [ ] The root `README.md` documents the implemented and supported API
      contract.

## Questions and decisions

- **Requirement question:** Confirm the public query vocabulary, defaults,
  bounds, sort keys/directions, text-match semantics, deterministic-order
  rule, and parameterized response shape. The main task records the planning
  recommendation; it is not approved behavior.

## Supporting details

- `read_all_notes()` in `src/app/api/notes.py` returns
  `await crud.get_all()`. `crud.get_all()` in `src/app/api/crud.py` selects
  all rows.
- `src/app/db.py` defines the SQLite notes table with `id`, `title`, and
  `description` columns.
- Existing service tests use `TestClient(app)` in `src/tests`; add focused
  HTTP-boundary evidence for the approved contract and preservation behavior.
- The root `README.md` currently says the collection route returns every
  note as a JSON array.

## Implementation plan

Status: Draft

**Design:** The service owns the public query contract and its validation.
Implement query behavior in the API/data-access boundary without changing
the existing no-parameter behavior. Make ordering deterministic for
pagination under the approved contract. Do not select a response shape or
query semantics before the open contract question is resolved.

**Order logic:** Confirm the contract first; then add regression coverage for
the unparameterized request, implement the query path, test the approved
conditions through HTTP, and update the root README. This establishes the
stable contract before 020 and 030 begin.

**Risks and way back:** An accidental change to the no-parameter query or
response breaks existing callers; explicitly test it. Unstable sorting or
incorrect filter semantics undermines pagination and filtering. Revert the
new parameterized path and its documentation to roll back this subtask while
leaving the existing collection route intact.

### Implementation decisions and open questions

- Resolve the contract question in this task before implementation.
- Keep the current parameter-free code path and JSON-array behavior intact.
- Use the database query path for filtering, ordering, and pagination once
  contract semantics are approved; test at the public HTTP boundary.

### Documentation

Update the root `README.md` with the finalized parameters, constraints,
filtering behavior, ordering guarantees, and response behavior. Keep the
existing unparameterized behavior clear. Do not document tentative options.

### Task checklist

- [ ] Confirm the public query contract.
- [ ] Add a regression test for the unparameterized response.
- [ ] Implement API and data-access behavior for the approved contract.
- [ ] Add HTTP-boundary tests for the approved query behavior and invalid
      inputs.
- [ ] Update the root `README.md`.
- [ ] Run the service test suite and record results.

### Requirement verification

- Query contract and backward compatibility: focused tests through
  `TestClient` verify each approved API condition and that an unparameterized
  request still returns the full collection as a JSON array. These tests
  cross the HTTP application boundary but not a real network socket.
- Documentation: the root README describes only the tested, approved
  contract.
- Not covered: client and CLI behavior, which are verified by dependent
  tasks.
