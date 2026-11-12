# Add optional pagination to `GET /notes/`

Add optional limit/offset pagination to the notes collection route while
preserving its unpaginated list response and leaving other CRUD routes
unchanged.

## Requirements checklist

- [ ] Paginated `GET /notes/` requests return a bounded slice in ascending ID
      order and provide the total note count in a response header.
- [ ] Requests without pagination retain the current full-list JSON array
      behavior.
- [ ] Invalid pagination values use normal FastAPI validation.
- [ ] Other CRUD routes remain unchanged.

## Questions and decisions

- **Open (requirement question):** What is the response header name for the
  total count? `X-Total-Count` is a conventional proposal, but the header name
  establishes a public HTTP contract.
- **Open (design decision):** What are the exact limit/offset semantics,
  including whether either parameter may be supplied alone, defaults, and
  numeric bounds? The request requires optional pagination and standard
  FastAPI validation but does not specify these details.
- **Open (design decision):** Should the count header appear only on paginated
  responses or also on unpaginated responses? The request requires it with
  pagination but does not state behavior without pagination.

## Supporting details

- **Fact:** `src/app/api/notes.py` currently returns `await crud.get_all()`
  from the collection route without query parameters.
- **Fact:** `src/app/api/crud.py` implements `get_all()` with an un-ordered
  `notes.select()` query and has no count or pagination operation.
- **Fact:** `src/app/db.py` defines `notes.id` as an integer primary key and
  uses SQLite through SQLAlchemy and `databases`.
- **Fact:** The application mounts the router under `/notes` and manages the
  database connection through its lifespan in `src/app/main.py`.
- **Fact:** Route tests use `TestClient` via `src/tests/conftest.py`.
  `src/tests/test_notes.py` currently checks that collection output is a list
  and that creation returns status 201.
- **Fact:** The root `README.md` is the user-facing API documentation and
  currently says the collection returns every note as a JSON array. There is
  no `docs/index.md`.
- **Fact:** `docs/development/documentation.md` specifies the local
  documentation policy; the README should be updated in the same change as
  the behavior.
- **Planning constraint:** This task records a plan only. It does not
  authorize implementation.

## Implementation plan

Status: Draft

### Design

Keep the collection response as a JSON array and add optional query parameter
handling to `GET /notes/`. The paginated query must order notes by ascending
`id`, apply the agreed limit/offset semantics, and retrieve the total note
count for the response header. Keep the unpaginated full-list behavior intact.
The collection route and its query support own this change; other CRUD route
contracts and behavior are outside scope.

Use FastAPI's normal query parameter validation for invalid values rather than
custom validation or error handling. The parameter defaults, bounds, header
name, and header presence when no pagination is requested remain unresolved
until agreed. Do not encode assumptions about these public semantics as
implementation requirements before resolving the questions above.

The route test suite is the decisive evidence because it exercises query
parameters, database-backed results, response body, headers, and framework
validation together through the HTTP boundary. Existing tests are too limited
to establish the new pagination contract or prove CRUD isolation by themselves.

### Risks and the way back

- The public contract can diverge from client expectations if parameter
  defaults, bounds, or the count-header name are guessed. Resolve those
  questions before implementation and document the agreed contract.
- Changing `get_all()` itself risks altering the unpaginated path or callers.
  Prefer dedicated query support or another implementation that preserves its
  existing behavior.
- The blast radius should remain limited to collection handling and its query
  support. If regressions appear, revert those changes; no data migration is
  needed.
- Updating the README before semantics are resolved can publish incorrect
  guidance; make the documentation update with the final behavior.

### Order logic

Resolve the public and design questions first, because implementation,
validation assertions, and README wording depend on them. Then implement the
query and route behavior, add route-level regression coverage, and update the
README in the same change. Focused route checks establish the key behavior
before any broader suite is attempted. Execution can stop safely after those
checks if broader checks are unavailable, but the documentation update remains
part of completion.

### Implementation decisions and open questions

- Preserve the JSON array response shape in both unpaginated and paginated
  modes.
- Ensure paginated results are ordered by ascending `id` and include a total
  count header using the name agreed before implementation.
- Resolve the questions in `Questions and decisions` before implementation;
  do not invent parameter bounds, defaults, or unpaginated header behavior.

### Documentation

Update the root `README.md` in the implementation change to explain the
confirmed query parameter behavior, ascending-ID slice, and total-count
header. Correct its current full-list description to reflect that pagination
is optional while preserving the documented unpaginated behavior. Do not add
a separate documentation page for this focused endpoint change.

### Task checklist

- [ ] Resolve the count-header name, parameter defaults/bounds, and whether
      either parameter can be used alone.
- [ ] Resolve whether the count header is present on unpaginated responses.
- [ ] Implement collection pagination and count retrieval without changing
      the unpaginated full-list behavior or other CRUD routes.
- [ ] Add HTTP route tests for pagination, ascending-ID ordering, total count,
      unpaginated compatibility, invalid-value validation, and CRUD
      non-regression.
- [ ] Update the root README to document the agreed API behavior.

### Requirement verification

- Paginated slice and total: an HTTP route test against notes with known IDs
  verifies ascending-ID order, the requested bounded slice, and the agreed
  total-count header. It does not cover deployed-server behavior or
  concurrent writes during separate slice/count queries.
- Unpaginated compatibility: an HTTP route test without pagination verifies
  the existing full-list JSON array behavior and the agreed header behavior.
- Validation: HTTP requests with values invalid under the agreed parameter
  contract verify FastAPI's normal validation response; no custom error
  behavior is required.
- CRUD isolation: route-level regression checks verify the existing
  create/read/update/delete behavior remains unchanged. They do not establish
  deployment or persistence behavior beyond the test application's actual
  route path.

### Additional implementation verification

Run the focused notes API tests and then the broader project test suite if
available. Routine test results support the requirement evidence above; they
do not replace the HTTP route checks.