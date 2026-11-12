# 010 — API query contract and implementation

Define and implement bounded pagination, stable sorting, and optional text
filtering on the public notes collection route. Preserve the current
unparameterized response and behavior, and settle the contract before either
consumer adopts it.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: none.

## Requirements checklist

- [ ] The collection API supports bounded pagination, stable sorting, and
  optional text filtering under a decided, documented public contract.
- [ ] Requests without query options preserve the current behavior and
  response shape.
- [ ] The root README documents the supported API query behavior alongside
  its implementation.
- [ ] The contract and API behavior are verified before client or CLI work
  begins.

## Questions and decisions

- Decided (user-approved 20261105); the full contract is recorded in the plan
  below. Values proposed in this Draft plan and fixed on its approval:
  maximum `limit` 100, case-insensitive `q`.
- Preserve the current JSON-array response and the no-parameter behavior.

## Supporting details

- `GET /notes/` currently calls the unparameterized `crud.get_all()` path.
  Keep that path available for requests without query options.
- The notes table stores `id`, `title`, and `description`; it has no
  timestamps.
- Service tests exercise the real FastAPI app through `TestClient`. Existing
  collection coverage only checks a successful list response.
- Tests share one real SQLite file and are not reset between tests; new test
  data should use a unique marker prefix so assertions stay deterministic.
- FastAPI `Query` constraints (`ge`/`le`, enumerated choices) produce the
  required 422 responses without custom error handling. LIKE metacharacters
  in `q` (`%`, `_`) must be escaped so the filter matches literally.

## Implementation plan

Status: Draft

The decided contract, recorded here so consumers build on one statement:

| Parameter | Meaning | Constraint | Default |
| --- | --- | --- | --- |
| `limit` | page size | integer 1–100 | omitted → no bound |
| `offset` | rows to skip | integer ≥ 0 | 0 |
| `sort` | sort key | `id`, `title`, `description` | `id` |
| `order` | direction | `asc`, `desc` | `asc` |
| `q` | text filter | case-insensitive substring over `title` or `description` | omitted → no filter |

All parameters are optional; the response stays the current bare JSON array;
ordering is always a total order — the chosen key in the chosen direction,
then `id` ascending — so pages are stable; invalid values are rejected with
422 by request validation.

Implement the decided contract in the collection route and data-access
layer. Keep the no-option path behavior-compatible: an omitted `limit` adds
no LIMIT clause and offset 0 adds no OFFSET clause. Add route tests through
`TestClient` for filtering (over title, over description,
case-insensitivity, no match), bounds, sorting in both directions with an
`id` tie-break on duplicate keys, page boundaries, 422 rejections, and
no-option regression asserting the full seeded set, then update the root
README.

Risk and rollback: unstable ordering can cause records to repeat or disappear
between pages, while changed no-option behavior can break existing callers.
Test stable page boundaries and preserve the existing no-option path; revert
the additive route/query changes if compatibility fails.

### Implementation decisions and open questions

- The contract above is decided and recorded; do not allow the client or CLI
  to set a competing contract.
- Ordering (sort key, then `id` ascending) is applied to every request,
  including no-option requests; it matches the current observed SQLite
  storage order and is what makes pagination stable.
- Keep the response as the current bare JSON array.
- No schema or persisted-data changes are planned.

### Documentation

- Update the root README in place with the implemented parameters and
  semantics. No new specification page is planned.

### Task checklist

- [ ] Decide and record the public query parameter contract.
- [ ] Implement validated API query behavior while preserving the
  no-parameter path.
- [ ] Add route tests for the contract and compatibility behavior.
- [ ] Update the root README.
- [ ] Complete API verification before starting dependent consumer work.

### Requirement verification

- Query behavior and invalid inputs: route tests through `TestClient` against
  the real service application, covering the decided contract.
- Compatibility: a no-parameter route regression test checks the current
  full-array response and response shape.
- Contract-first gate: record successful API verification before either
  dependent subtask starts.
- Documentation: review the root README against the implemented API.
- This subtask does not cover network transport or client/CLI behavior; the
  CLI integration check in subtask 030 owns the production path.