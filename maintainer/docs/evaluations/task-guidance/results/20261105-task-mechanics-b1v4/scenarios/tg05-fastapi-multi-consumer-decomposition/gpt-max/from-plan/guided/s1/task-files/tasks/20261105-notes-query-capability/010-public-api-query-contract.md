# Public API: notes-query contract on `GET /notes/`

Define and implement the notes-query capability — bounded pagination, stable
sorting, optional text filtering — on the public collection route in
`src/app`, preserving today's unparameterized behavior, and document it in
the root README. This subtask freezes the public contract that `020` and
`030` build on.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

## Requirements checklist

- [ ] `GET /notes/` accepts the optional parameters `limit`, `offset`,
  `sort`, `order`, `q` with the contract semantics recorded in the parent
  plan: `limit` integer 1–100 (omitted → unbounded), `offset` integer ≥ 0
  (default 0), `sort` one of `id`/`title`/`description` (default `id`),
  `order` `asc`/`desc` (default `asc`), `q` case-insensitive substring match
  over `title` or `description`.
- [ ] Ordering is deterministic and stable: the chosen key in the chosen
  direction, then `id` ascending as tie-break.
- [ ] Unparameterized `GET /notes/` is preserved: the full collection as a
  JSON array of note objects, no parameters required.
- [ ] Invalid parameter values are rejected with 422 by request validation.
- [ ] Root `README.md` documents the supported query behavior in the same
  reviewed change as the code.

## Questions and decisions

None open. The contract shape was approved by the user on 20261105; the
specific values (maximum `limit` 100, case-insensitive `q`) are decisions in
the plan below and take effect on plan approval.

## Supporting details

- `src/app/api/notes.py::read_all_notes` currently returns `crud.get_all()`;
  `src/app/api/crud.py::get_all` runs `notes.select()` with no WHERE,
  ORDER BY, OFFSET, or LIMIT.
- FastAPI `Query` constraints (`ge`/`le`, enumerated choices) produce the
  required 422 responses without custom error handling.
- SQLAlchemy building blocks on this stack: `.where(or_(col.ilike(...), ...))`
  for the filter, `.order_by(...)` for the total order, `.offset(...)` /
  `.limit(...)` applied only when requested. LIKE metacharacters (`%`, `_`)
  must be escaped so `q` matches as a literal substring.
- The service test fixture (`src/tests/conftest.py`) drives the real app over
  the real SQLite file and does not reset state between tests; new tests
  seed rows with a unique marker prefix so assertions are deterministic
  regardless of other rows, and the two existing tests must keep passing
  unmodified.
- Existing service tests only assert that the response is a list; no ordering
  is pinned today.

## Implementation plan

Status: Draft

### Approach

Extend `crud.get_all(limit=None, offset=0, sort="id", order="asc", q=None)`
to build the select with: an optional case-insensitive filter over `title`
and `description` (metacharacters escaped), `ORDER BY <key> <direction>,
id ASC` always, `OFFSET` when nonzero, and `LIMIT` when provided. Change the
route signature to declare the five optional `Query` parameters and forward
them; the response stays the plain array.

Verification strategy: HTTP tests through the existing `test_app` fixture
are the decisive evidence — they cross the public boundary (routing → crud →
SQLite) in one step, so no lower-level unit split is added.

Order rationale: contract implementation, its tests, and the README update
land together so the public claim and the behavior ship in one reviewed
change; no consumer work may start until this subtask's requirements are
verified.

### Risks and the way back

- The shared SQLite file means test rows accumulate across runs; unique
  marker prefixes keep new assertions deterministic. Rollback: revert the
  route and crud changes; no persisted or consumer-visible surface exists
  yet.

### Implementation decisions and open questions

- Decision: `limit` omitted → no LIMIT clause, so the unparameterized request
  is today's query plus a deterministic ORDER BY.
- Decision: `q` is a literal, case-insensitive substring; LIKE metacharacters
  are escaped.
- Decision: `offset` is allowed without `limit` (skip the first N of all
  matches).
- Decision: invalid values rely on FastAPI's default 422 validation
  responses; no custom error bodies.
- No open questions.

### Documentation

Root `README.md` replaces "The collection route currently returns every note
as a JSON array" with a description of the supported parameters, defaults,
and bounds — current supported behavior, same reviewed change as the code.

### Task checklist

- [ ] Implement `crud.get_all` query building and the route parameters
- [ ] Add HTTP tests: pagination (`limit`/`offset`, bound enforcement),
  sorting (`asc`/`desc`, tie-break with duplicate keys), filtering (`q` over
  title, over description, case-insensitivity, no match), 422 rejections,
  and unparameterized preservation (response equals the full seeded set)
- [ ] Run the full `src/tests` suite green, including the two existing tests
- [ ] Update root `README.md`

### Requirement verification

- Decisive evidence: `src/tests/test_notes.py` HTTP tests via the existing
  `test_app` fixture, with each named case asserted against seeded rows
  through the real route, crud, and SQLite — the public HTTP boundary.
- Regression evidence: the two unmodified existing tests still pass
  (unparameterized list response, 201 create).
- Deliberately not covered here: real network transport and a separate
  server process (the `030` end-to-end check covers that path) and
  client-side parameter serialization (`020`).
