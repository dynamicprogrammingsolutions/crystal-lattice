# 010 — API: notes query contract

Define and implement the public HTTP notes-query contract on `GET /notes/`.
This task owns the contract consumed by 020 and 030 and must complete first.

Parent Task: tasks/20261102-notes-query-capability-2/000-main.md

## Requirements checklist

- [ ] The public collection endpoint supports bounded pagination, stable
      sorting, and optional text filtering according to the approved
      contract.
- [ ] The contract defines query names, accepted values, defaults, bounds,
      text-match semantics, deterministic ordering, and parameterized
      response shape before consumers rely on it.
- [ ] Requests without query parameters retain current behavior: all notes
      are returned as a JSON array.
- [ ] The root `README.md` documents the implemented and supported API
      contract.

## Questions and decisions

- **Requirement question:** Confirm the query vocabulary, defaults, bounds,
  sort keys and directions, text-match semantics, deterministic-order rule,
  and parameterized response shape before implementation.

## Supporting details

- `read_all_notes()` in `src/app/api/notes.py` returns
  `await crud.get_all()`. `crud.get_all()` in `src/app/api/crud.py` selects
  all rows.
- `src/app/db.py` defines the SQLite notes table with `id`, `title`, and
  `description` columns.
- Existing service tests use `TestClient` in `src/tests`; add focused
  HTTP-boundary evidence for the approved contract and preservation behavior.
- The root `README.md` currently says the collection route returns every
  note as a JSON array.

## Implementation plan

Status: Draft

**Design:** The service owns the public query contract and validation.
Implement query behavior at the API/data-access boundary without changing
the existing parameter-free behavior. Make ordering deterministic for
pagination according to the approved contract. Do not choose query
semantics or response shape before resolving the contract question.

**Order logic:** Confirm the contract first; then add regression coverage for
the unparameterized request, implement the query path, test the approved
conditions through HTTP, and update the root README. This establishes the
stable public contract before client or CLI work begins.

**Risks and way back:** Changing the parameter-free query or response can
break existing callers; explicitly test it. Unstable ordering or incorrect
filter semantics undermine pagination and filtering. Revert the additive
query path and its documentation to roll back this task while leaving the
existing collection route intact.

### Implementation decisions and open questions

- Resolve the public contract question before implementation.
- Keep the current parameter-free behavior and JSON-array response intact.
- Use the database query path for filtering, ordering, and pagination once
  semantics are approved; verify through the public HTTP route.

### Documentation

Update the root `README.md` with finalized parameters, constraints,
filtering behavior, ordering guarantees, and response behavior. Keep the
existing unparameterized behavior clear; do not document tentative options.

### Task checklist

- [ ] Confirm the public query contract.
- [ ] Add a regression test for the unparameterized response.
- [ ] Implement API and data-access behavior for the approved contract.
- [ ] Add HTTP-boundary tests for approved query behavior and invalid inputs.
- [ ] Update the root `README.md`.
- [ ] Run the service test suite and record results.

### Requirement verification

- Query contract and compatibility: focused `TestClient` tests verify each
  approved API condition and that an unparameterized request still returns
  the full collection as a JSON array. These tests cross the HTTP application
  boundary but not a real network socket.
- Documentation: the root README describes only the approved, tested
  contract.
- Not covered: client and CLI behavior, which are verified by dependent
  tasks.