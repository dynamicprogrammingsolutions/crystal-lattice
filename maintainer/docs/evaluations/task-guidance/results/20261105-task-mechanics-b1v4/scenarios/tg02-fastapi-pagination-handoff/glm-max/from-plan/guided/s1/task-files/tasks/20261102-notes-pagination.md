# Add optional pagination to `GET /notes/`

Add optional limit/offset pagination to the notes collection endpoint while preserving its existing unpaginated response behavior.

## Requirements checklist

- [ ] Paginated `GET /notes/` requests return a bounded slice of notes in ascending ID order and include the total note count in a response header.
- [ ] Requests without pagination continue returning the full list as a JSON array.
- [ ] Invalid pagination values use normal FastAPI validation.
- [ ] Other CRUD routes remain unchanged.

## Questions and decisions

- **Requirement question:** What is the response header name for the total note count? `X-Total-Count` is a conventional option, but the name establishes a public HTTP contract.
- **Design question:** Which numeric bounds make a limit or offset invalid? The implementation should use FastAPI's normal validation and should not add unspecified bounds or custom error behavior.

## Supporting details

- The collection route currently returns `crud.get_all()` directly; its database query has no explicit ordering or pagination.
- The existing notes tests use FastAPI's `TestClient`, which can verify request parameters, response body, headers, and validation at the route boundary.
- The root `README.md` is the available user-facing API documentation. There is no `docs/index.md`.
- `docs/development/documentation.md` describes the repository's documentation conventions.

## Implementation plan

Status: Draft

Keep the public response as an array. Add optional `limit` and `offset` query parameters to the collection route, and retrieve the requested slice in ascending ID order. Include the total note count in the agreed response header. Preserve the current full-list behavior when pagination is not requested. Keep the implementation scoped to the collection path and supporting query behavior; do not alter read-by-ID, create, update, or delete behavior.

Use standard FastAPI parameter validation for invalid pagination values. Resolve the applicable numeric bounds before implementation rather than adding unapproved bounds or custom validation behavior.

The main regression risk is changing existing list behavior or affecting unrelated CRUD routes. Focused route tests should exercise the actual HTTP route and verify the unpaginated array, paginated ordering and slice, count header, and validation. Existing CRUD coverage and a focused route regression check should establish that other routes remain unchanged. If regressions occur, revert the collection route and its supporting query changes without changing other CRUD paths.

The work order is contract resolution, collection query and route implementation, route-level regression tests, and README update. Contract resolution blocks implementation and test expectations; the README should be updated in the same change as the behavior. The task can stop after the focused route evidence if broader checks are unavailable, but documentation remains part of completion.

### Implementation decisions and open questions

- The implementation boundary is the collection endpoint and its supporting query behavior; other CRUD routes remain out of scope.
- The response remains a JSON array rather than becoming a pagination envelope.
- The total-count header name and numeric bounds require resolution before implementation.
- `X-Total-Count` is a recommendation for the header name, not an approved requirement.

### Documentation

Update the root `README.md` to describe the supported pagination parameters, ordering, and total-count header after resolving their contract. Keep the documentation update with the behavior change; do not add a new documentation structure for this focused API update.

### Task checklist

- [ ] Resolve the total-count header name and pagination bounds.
- [ ] Implement optional collection pagination with ascending-ID ordering.
- [ ] Add route tests for unpaginated compatibility, pagination, count header, and validation.
- [ ] Verify the other CRUD routes remain unchanged.
- [ ] Update the root README for the confirmed API behavior.

### Requirement verification

- Full-list compatibility: a route-level `GET /notes/` request without pagination returns a JSON array containing the full list.
- Pagination and total: route-level requests verify ascending IDs, the requested slice, and the total-count response header.
- Validation: route-level requests with invalid values verify FastAPI's normal validation response for the resolved parameter contract.
- CRUD isolation: route-level regression checks verify other CRUD routes remain unchanged. These checks do not claim broader deployment behavior beyond the test application's HTTP route path.

### Additional implementation verification

- Run the focused notes API tests, then the project test suite if available. These are routine quality checks and do not replace the route-level evidence above.