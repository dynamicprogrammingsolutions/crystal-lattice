# Notes list pagination (`limit`/`offset` + total-count header)

Add optional `limit`/`offset` pagination to `GET /notes/`: clients can request a
bounded ascending-ID slice of notes and receive the total note count in a
response header, while requests without pagination keep the current full-array
behavior and all other notes routes stay unchanged.

Planning handoff only. The execution plan below is a Draft; implementation has
not been approved or started.

## Requirements checklist

- [ ] R1: `GET /notes/` accepts optional `limit` and `offset` query parameters; when
      pagination is requested, the response body is a bounded slice of notes ordered by
      ascending `id`.
- [ ] R2: A paginated response carries the total count of notes in the whole collection
      (not the size of the returned slice) in a response header (name pending Q1).
- [ ] R3: Requests without pagination parameters return the same full JSON array as
      today — unchanged status code, body shape, and content.
- [ ] R4: Invalid `limit`/`offset` values are rejected through FastAPI's normal query
      validation (standard 422), per the parameter contract approved under Q2.
- [ ] R5: The other notes routes (`GET /notes/{note_id}/`, `POST /notes/`,
      `PUT /notes/{note_id}/`, `DELETE /notes/{note_id}/`) keep their current contracts
      and behavior.
- [ ] R6: `README.md` describes the implemented list behavior, updated in the same
      reviewed change as the code (`AGENTS.md` documentation policy: new public claims
      ship with the code that makes them true).

## Open questions and decisions

These change required outcomes; resolve before execution approval. Recommendations
need explicit user confirmation.

- Q1 (material — public HTTP contract): name of the total-count response header.
  Recommendation: `X-Total-Count`.
- Q2 (material — validation behavior and API semantics): parameter bounds and mixed
  presence. Recommendation: `limit` integer ≥ 1, `offset` integer ≥ 0; supplying
  either parameter selects the paginated path, with the omitted one defaulting
  naturally (`offset` → 0; `limit` omitted → rest of the list). Non-integer or
  out-of-range values produce FastAPI's standard 422.
- Q3 (requirement question): does the total-count header appear on unpaginated
  responses too, or only when pagination parameters are supplied? Recommendation:
  only on paginated responses — that keeps unpaginated responses byte-identical to
  today, the conservative reading of R3; unpaginated clients can count the array
  themselves.

No other requirement-level questions. Local implementation choices (crud function
names, header-setting mechanism, exact SQLAlchemy query spelling) stay with
implementation.

## Supporting details

Facts from investigation (2026-10-29):

- App layout: FastAPI app in `src/app/main.py` mounts the notes router
  (`src/app/api/notes.py`) under prefix `/notes`. All database access goes through
  `src/app/api/crud.py` against `databases` (async SQLite at `./notes.db`; table
  `notes(id PK, title, description)` defined in `src/app/db.py`).
- Current `read_all_notes()` (src/app/api/notes.py:8) takes no parameters and returns
  `crud.get_all()` — the whole table as a JSON array. R3 preserves exactly this path;
  the plan leaves the unpaginated code path untouched so compatibility holds by
  construction, not by re-creating old behavior in a new path.
- The paginated path needs nothing new from the stack: SQLAlchemy Core supports
  `order_by(notes.c.id)`, `.limit()`, `.offset()`, and `func.count()` on the existing
  table, and `databases` exposes `fetch_all`/`fetch_val`. Dependencies are unpinned in
  `pyproject.toml`, so exact query spelling is an implementation detail.
- Tests: `src/tests/conftest.py` provides a `test_app` fixture (Starlette `TestClient`
  around the real app, not entered as a context manager); `src/tests/test_notes.py`
  currently only asserts list-200/is-array and POST-201. Tests import `app.main`
  directly, so run them as `python -m pytest tests` from `src/` (running via
  `python -m` puts `src/`, the working directory, on `sys.path`; running
  `pytest src/tests` from the repo root does not).
- Assumption pending baseline verification: because the fixture does not enter the
  `TestClient` context, app lifespan (which connects the database) may not run, and
  queries could fail on an unconnected database. The baseline suite could not be
  executed during planning: project dependencies are not installed in this workspace
  (`ModuleNotFoundError: databases`), and planning does not install dependencies.
  Execution must establish the baseline first; only if it proves the connection
  problem real, entering the client context in the fixture (`with TestClient(app)`)
  is the required test-infrastructure repair — harness correctness for clean
  evidence, not a product change.
- `README.md` currently states the collection route "returns every note as a JSON
  array"; that claim becomes stale with this change and must be updated in the same
  change (R6). No `docs/index.md` exists; no new documentation structure is warranted
  (smallest-structure rule). This variant has no independently maintained client/CLI
  package, so the HTTP API is the only public boundary affected.
- Prior work: two earlier Draft planning files for this same request already exist
  untracked under `tasks/` (`20261029-notes-pagination.md`,
  `20261029-notes-pagination-2.md`); this file continues from them and captures the
  presented plan. They were left untouched.
- Single task, no subtasks: pagination is one HTTP capability with one owner and one
  decisive check through the real route; testing and documentation stay with the
  owning task.

Rejected/unexplored options: none attempted. During planning only this task file was
created; no repository code, tests, or documentation were modified.

## Execution plan
Status: Draft

Design — component responsibilities and data flow:

- `src/app/api/notes.py`: `read_all_notes(limit, offset)` owns the HTTP contract.
  Optional `Query` parameters typed and constrained per approved decision Q2; the
  injected `Response` object sets the total-count header (name per Q1) on paginated
  responses only (per Q3). The body stays a JSON array of notes in both modes — no
  envelope, no response-model change.
- `src/app/api/crud.py`: owns data access. Add a total-count function
  (`func.count()` over `notes` via `fetch_val`/`fetch_one`) and an ordered paged
  fetch (`notes.select().order_by(notes.c.id).offset(offset).limit(limit)`). The
  existing unpaginated path remains unchanged.
- `src/app/db.py`, `src/app/api/models.py`, and every other route handler: unchanged
  (R5). Adding query parameters does not affect FastAPI path matching, so
  `/{note_id}/` routing is unaffected.

Compatibility and validation: pagination is selected only when a parameter is
supplied (per Q2). Validation is delegated entirely to FastAPI (`Optional[int]` +
`Query` constraints), so invalid input yields the framework's standard 422 with no
custom error handling (R4). The paginated query sorts explicitly by ascending `id`;
the unpaginated path keeps its current ordering behavior (R3).

Verification strategy: extend `src/tests/test_notes.py` with integration tests
through `test_app`, crossing the real public boundary (TestClient → FastAPI app →
`databases`/SQLite; no mocks). Seed data through `POST /notes/` to stay on the
public path. Cases: ascending-ID slice for given `limit`/`offset`; header total on
a partial page; offset beyond the end → empty array with unchanged total;
unpaginated request → full array; invalid `limit` (0, negative, non-integer) and
invalid `offset` (negative, non-integer) → 422; a compact
create→read→update→delete regression for R5 (the existing suite covers only POST).

Steps:

1. Establish the baseline: install project dependencies per repo convention, run
   `python -m pytest tests` from `src/`, and confirm collection and passes. Apply
   the fixture repair from Supporting details only if the baseline proves it
   necessary.
2. Resolve Q1–Q3 with the user; update requirements/plan if the answers differ from
   the recommendations.
3. Add the total-count and ordered paged-fetch functions to `src/app/api/crud.py`.
4. Wire optional `limit`/`offset` Query parameters, explicit ascending-ID ordering,
   and the total-count header into `read_all_notes`, leaving the unpaginated path
   untouched.
5. Extend `src/tests/test_notes.py` per the verification strategy.
6. Update the `README.md` collection-route paragraph to describe the optional
   parameters, ascending-ID ordering, and the total-count header.
7. Run the full notes suite from `src/`; confirm clean collection and all tests
   passing.

### Implementation decisions and open questions
- Q1–Q3 (above) are unresolved and block execution; recommendations are recorded
  under Open questions and decisions. Remaining choices are local and reversible:
  crud function names, use of the injected `Response` for the header, and exact
  SQLAlchemy query spelling.
- Deliberate non-goals: no response envelope or body-shape change; no ordering
  change to the unpaginated path; no new dependencies; no changes to any other
  route.

### Documentation
`README.md` (user-facing API description at repo root, which owns the service)
gains a short statement of the optional `limit`/`offset` parameters,
ascending-ID ordering, and the total-count header, replacing the current "returns
every note as a JSON array" claim. No new pages or directories. Updated in the
same reviewed change as the code so no public claim is left unsupported.

### Task checklist
- [ ] Run and confirm the baseline suite from `src/` (apply fixture repair only if
      the baseline proves it necessary).
- [ ] Resolve Q1–Q3 with the user.
- [ ] `src/app/api/crud.py`: add total-count and ordered paged-fetch functions.
- [ ] `src/app/api/notes.py`: optional `limit`/`offset` Query parameters; header on
      paginated responses; unpaginated path unchanged.
- [ ] `src/tests/test_notes.py`: add pagination, header-total, empty-page,
      unpaginated-compat, validation-422, and CRUD-regression tests.
- [ ] `README.md`: update the collection-route description.
- [ ] Run the full notes suite from `src/` with clean collection and a green exit.

### Requirement verification
- R1 (optional params, ascending-ID bounded slice): integration test through
  `GET /notes/` asserts the returned IDs are the expected ascending slice for
  given `limit`/`offset` (real HTTP → app → SQLite boundary).
- R2 (total count header): same-boundary test asserts the header equals the seeded
  collection size on a partial page and on an empty page (offset past the end),
  proving it counts the collection rather than the slice.
- R3 (unpaginated unchanged): test without parameters asserts 200 and the full
  seeded array; plus a header-absence assertion if Q3 resolves to paginated-only.
- R4 (FastAPI validation): tests assert 422 with FastAPI's standard error body for
  non-integer and out-of-range values per Q2.
- R5 (other routes unchanged): existing POST coverage plus the new compact
  create→read→update→delete regression through the real routes; handlers untouched
  in the diff.
- R6 (README): the updated paragraph is reviewed against implemented behavior in
  the same change (documentation review; no automated check beyond consistency
  with the passing tests).

### Additional implementation verification
- Full suite run from `src/` with clean collection and exit 0, compared against the
  baseline result recorded at execution start.
- Sanity check that the generated OpenAPI schema exposes the new query parameters
  on `GET /notes/` and leaves the other paths' schemas unchanged
  (public-contract self-documentation).
