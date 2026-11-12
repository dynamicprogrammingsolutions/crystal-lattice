# 010 — API: notes query contract

Define and implement the public HTTP notes-query contract on `GET /notes/`.
This task owns the contract consumed by 020 and 030 and must complete first.

Parent Task: tasks/20261102-notes-query-capability-3/000-main.md

## Requirements checklist

- [ ] The public collection endpoint supports bounded pagination, stable
      sorting, and optional text filtering according to the approved contract.
- [ ] The contract specifies query names, accepted values, defaults, bounds,
      text-match semantics, and deterministic ordering before consumers rely
      on it.
- [ ] Requests without query parameters retain current behavior: all notes
      are returned as a JSON array.
- [ ] The root `README.md` documents the implemented API contract.

## Questions and decisions

- **Requirement question:** Confirm query vocabulary, defaults, bounds, sort
  keys and directions, text-match semantics, deterministic ordering, and
  parameterized response shape. The main task's recommendation is not an
  approved contract.

## Supporting details

- `read_all_notes()` in `src/app/api/notes.py` calls `crud.get_all()`;
  `src/app/api/crud.py` selects all rows.
- `src/app/db.py` defines the SQLite notes table with `id`, `title`, and
  `description`.
- Existing service tests use `TestClient`; add focused evidence at the HTTP
  application boundary for the approved behavior and preservation case.
- The root README currently says the collection route returns every note as
  a JSON array.

## Implementation plan

Status: Draft

**Design:** The service owns query contract and validation. Implement query
behavior at the API/data-access boundary without changing no-parameter
behavior. Make ordering deterministic for pagination under the approved
contract. Do not choose response shape or semantics before the open contract
question is resolved.

**Order logic:** Confirm the contract first, then pin unparameterized behavior,
implement the query path, test approved conditions through HTTP, and update
service documentation. This establishes a stable contract before 020 and 030.

**Risks and way back:** Changing the existing response breaks callers; test
that path explicitly. Unstable ordering or incorrect filter behavior weakens
pagination correctness. Roll back the added parameterized path and its
documentation while leaving the existing collection route intact.

### Implementation decisions and open questions

- Resolve the public contract question before implementation.
- Keep the existing parameter-free JSON-array behavior intact.
- Use the database query path for filtering, ordering, and pagination once
  semantics are approved; verify through HTTP.

### Documentation

Update the root README with finalized parameters, constraints, filtering,
ordering guarantees, and response behavior. Do not document tentative options.

### Task checklist

- [ ] Confirm the public query contract.
- [ ] Add a regression test for the unparameterized response.
- [ ] Implement API and data-access behavior for the approved contract.
- [ ] Add HTTP-boundary tests for query behavior and invalid inputs.
- [ ] Update the root README.
- [ ] Run service tests and record results.

### Requirement verification

- Focused `TestClient` tests verify approved API conditions and the unchanged
  unparameterized array response. They cross the HTTP application boundary,
  not a real network socket.
- The root README describes only the tested, approved contract.
- Client and CLI behavior are verified by dependent tasks.