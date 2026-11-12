# Add Optional Notes-List Pagination

Plan optional limit/offset pagination for `GET /notes/`, including an ascending-ID slice and a response header containing the total note count.

## Requirements checklist

- [ ] `GET /notes/` accepts optional pagination and returns the requested notes as an ascending-ID slice.
- [ ] A paginated response includes the total note count in a response header.
- [ ] Requests without pagination retain the current full-list JSON array behavior.
- [ ] Invalid pagination values receive normal FastAPI validation responses.
- [ ] Other CRUD routes remain unchanged.

## Questions and decisions

- The response header name is unresolved. Recommendation: `X-Total-Count`; this is a public HTTP contract and needs approval before implementation.
- Confirm whether the total-count header is required only when pagination is requested or on every collection response. The prior plan assumed it is present for paginated responses.

## Supporting details

- `src/app/api/notes.py` currently implements the collection route by returning `crud.get_all()`.
- `src/app/api/crud.py` uses SQLAlchemy Core through the `databases` package; the notes table has an integer primary key named `id`.
- `src/tests/test_notes.py` contains minimal route-level coverage, and `src/tests/conftest.py` provides a FastAPI `TestClient`.
- `README.md` currently describes the collection route as returning every note as a JSON array.
- `docs/development/index.md` states that no notes-query specification exists. No documentation restructure is needed for this focused change.
- No task-file template or existing pagination-specific task was found; this is a single API capability, so one task file is appropriate.

## Implementation plan

Status: Draft

Keep this change within the notes collection boundary: add validated optional query parameters to `GET /notes/`, use storage queries that return notes in ascending `id` order with the requested offset and optional limit, and obtain the total count independently of the selected slice. Preserve the existing JSON array shape. Return the count in the approved response header when pagination is requested. Do not change the read-one, create, update, or delete routes.

Use non-negative values for both parameters, with omitted parameters retaining the existing full-list behavior. Resolve the header name and whether it is emitted for unpaginated requests before implementation; do not silently choose a different public contract. Update the maintained README in the implementation change so its public API description stays aligned with supported behavior.

Order the work by establishing and testing the collection contract first, then implement the query behavior, verify the public route response and regression boundaries, and update documentation alongside the implementation. The decisive evidence is route-level testing through FastAPI and the real database adapter; CRUD tests or mocked query behavior alone do not establish the HTTP contract. Stop before implementation if the header contract remains unresolved.

The main risks are changed ordering or default-list behavior, a total count accidentally reflecting only the page, and unintended changes to other routes. Focused API regression tests mitigate these risks. The change is reversible by reverting the collection-route and list-query changes together; it introduces no schema or persisted-data migration.

### Implementation decisions and open questions

- Proposed parameter validation accepts non-negative `limit` and `offset`; invalid values use FastAPI’s standard request validation.
- The slice ordering is ascending by note `id`.
- Open contract decisions: response header name and whether the total-count header appears on unpaginated responses. Recommended header name: `X-Total-Count`.
- Preserve array response serialization and keep all non-collection CRUD routes out of scope.

### Documentation

- Update the current API behavior in `README.md` in the same change as implementation.
- Do not add a notes-query specification or restructure documentation for this isolated feature.

### Task checklist

- [ ] Resolve the response-header contract before implementation.
- [ ] Add optional validated pagination parameters to `GET /notes/`.
- [ ] Add ascending-ID sliced listing and independent total-count retrieval.
- [ ] Add focused API tests for default behavior, slices, count header, validation, and unchanged CRUD routes.
- [ ] Update the README to describe verified behavior.

### Requirement verification

- Optional ascending-ID slice, default full-list array, and count header: exercise the real FastAPI route and database adapter with multiple notes; verify paginated slices, ascending order, total count independent of page size, and the unpaginated array behavior. This does not cover unrelated deployment or concurrency behavior.
- Invalid values: request invalid `limit`/`offset` values through the public test client and assert the normal FastAPI validation status and response. Do not assert behavior for unresolved or unapproved input contracts.
- Other CRUD routes: run focused route regression coverage showing create/read/update/delete behavior remains intact. This does not substitute for the collection-route integration check.

### Additional implementation verification

- Run the focused notes API test suite after implementation; report any broader suite that is not run.