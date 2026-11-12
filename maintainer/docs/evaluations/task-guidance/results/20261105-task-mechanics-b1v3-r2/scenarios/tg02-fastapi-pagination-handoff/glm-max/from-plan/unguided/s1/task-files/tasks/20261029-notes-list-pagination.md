# Add pagination to the notes collection

Plan optional pagination for `GET /notes/` while preserving its existing default response and leaving other CRUD routes unchanged.

## Requirements checklist

- [ ] Accept optional `limit` and `offset` query parameters on `GET /notes/` to request a bounded slice ordered by ascending note ID.
- [ ] Return the total note count in a response header for paginated collection requests.
- [ ] Preserve the current full-list JSON array behavior when pagination parameters are omitted.
- [ ] Use normal FastAPI validation for invalid pagination values.
- [ ] Leave the behavior of the other CRUD routes unchanged.

## Unresolved questions and decisions

- **Decision question:** Which response-header name should carry the total count? The request does not specify one. Recommendation: `X-Total-Count`, a common list-pagination header; needs user confirmation.
- **Decision question:** What valid ranges should `limit` and `offset` have (for example, whether zero is valid for `limit`)? FastAPI should produce validation errors, but the accepted ranges are unspecified. Recommendation: both optional integers constrained to `ge=0` with no upper cap, so `limit=0` returns an empty list plus the header; needs user confirmation.

## Supporting details

- **Fact:** `src/app/api/notes.py` implements the collection route and currently calls `crud.get_all()` without query parameters.
- **Fact:** `src/app/api/crud.py` selects all notes without explicit ordering or pagination, using the async `databases` connection and SQLAlchemy table.
- **Fact:** `src/tests/test_notes.py` currently checks that the collection response is a list and that note creation returns `201`.
- **Fact:** The root `README.md` says the collection route currently returns every note as a JSON array.
- **Fact:** No notes-query specification exists (`docs/development/index.md`); this task file is the repository's only task structure.
- **Fact:** The app mounts the notes router at `/notes` and connects/disconnects the async database in the lifespan handler (`src/app/main.py`); storage is a SQLite file at `./notes.db`, created at import time (`src/app/db.py`) and never reset between runs. The repository has no `.gitignore`, so `notes.db` is untracked build output that must not be committed.
- **Fact:** `src/tests/conftest.py` returns `TestClient(app)` without entering it as a context manager, so lifespan (database connect) behavior depends on the installed Starlette version. No pre-provisioned environment was found in this workspace (system Python lacks the project dependencies, which are also not declared in `pyproject.toml`), so execution must verify the baseline harness before changing code.
- **Fact:** This variant contains no client package or CLI; the HTTP API is the only deliverable boundary.
- **Decision:** Keep the HTTP behavior change scoped to collection listing; do not alter the read, create, update, or delete routes.
- **Decision:** Apply ascending-ID ordering and the limit/offset slice only when pagination parameters are provided; the non-paginated query path stays untouched so the default response keeps its current behavior exactly.

## Execution plan

Status: Draft

Add query handling to the notes collection endpoint and extend the CRUD query path to provide an ascending-ID slice and an independent total count. Preserve the current array response when both pagination parameters are omitted. For requests using pagination, expose the total count through a response header. Use FastAPI parameter validation so malformed or out-of-range values follow FastAPI's normal error response. Resolve the header name and accepted parameter ranges before implementation; do not invent those public interface details.

Tests should exercise the real HTTP route and database-backed CRUD path: default response compatibility, stable ascending-ID ordering, limited and offset slices, total-count header for paginated requests, empty/out-of-range slices, and invalid parameter validation. Cover the other CRUD routes for unchanged behavior. Update `README.md` in the same implementation change to explain the supported pagination parameters and count header. Run the focused notes API tests.

### Implementation decisions and open questions

- Keep pagination at the collection-query boundary; do not add pagination behavior to item or mutation routes.
- Confirm the count header name and valid ranges for `limit` and `offset` before execution.
- Draft status does not authorize implementation.

### Documentation

- Update `README.md` to document current supported `GET /notes/` pagination behavior and the total-count header when implementation is complete.
- Do not add a separate documentation page for this small API behavior.

### Task checklist

- [ ] Resolve the response-header name and valid parameter ranges (with the user).
- [ ] Verify the baseline before changing code: provision or confirm an environment with the project dependencies, run the existing `src/tests` suite, and record whether the `TestClient` harness reaches the app with a connected database.
- [ ] Implement optional pagination in the collection route and query path.
- [ ] Add API-level tests for pagination, compatibility, validation, and CRUD-route regression.
- [ ] Update `README.md` with the implemented public behavior.
- [ ] Run focused notes API tests and record results.

### Requirement verification

- Optional bounded slice and ascending-ID ordering: verify through requests to `GET /notes/` backed by the real database/query path, with enough notes to distinguish ordering, limit, and offset.
- Total count header: verify on a paginated HTTP request where the returned slice is smaller than the total matching collection.
- Default full-list array: verify a request without pagination still returns a JSON array containing the full collection.
- FastAPI validation: verify invalid values return FastAPI's normal validation response at the HTTP boundary.
- Other CRUD routes unchanged: run regression requests covering create, read, update, and delete through the existing API path.

### Additional implementation verification

- The baseline harness verification in the task checklist is a distinct risk gate: if `TestClient` used without a context manager does not run the lifespan, fix the shared fixture minimally before new tests rely on it.
- Confirm the total-count query works on the installed SQLAlchemy version, for example `select(func.count()).select_from(notes)` executed through the `databases` connection.
- After implementation, leave the working tree free of incidental artifacts (do not commit the generated `notes.db`).