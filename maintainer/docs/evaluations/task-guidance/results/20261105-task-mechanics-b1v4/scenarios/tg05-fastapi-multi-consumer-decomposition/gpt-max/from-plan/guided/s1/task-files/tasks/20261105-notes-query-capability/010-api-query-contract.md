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

- Decide and record parameter names, page bounds/defaults, supported sort
  keys/directions, and text-match semantics before implementing the route.
  The original recommendation was offset pagination, a maximum page size,
  deterministic tie-breaking, and substring filtering over note text; exact
  contract details remain open.
- Preserve the current JSON-array response and the no-parameter behavior.

## Supporting details

- `GET /notes/` currently calls the unparameterized `crud.get_all()` path.
  Keep that path available for requests without query options.
- The notes table stores `id`, `title`, and `description`; it has no
  timestamps.
- Service tests exercise the real FastAPI app through `TestClient`. Existing
  collection coverage only checks a successful list response.

## Implementation plan

Status: Draft

Implement the approved query contract in the collection route and data-access
layer. Keep the no-option path behavior-compatible. Use API-level validation
for the public parameter contract and deterministic ordering for paginated
results. Add route tests for filtering, bounds, sorting, page boundaries,
and no-option regression, then update the root README.

Risk and rollback: unstable ordering can cause records to repeat or disappear
between pages, while changed no-option behavior can break existing callers.
Test stable page boundaries and preserve the existing no-option path; revert
the additive route/query changes if compatibility fails.

### Implementation decisions and open questions

- Resolve the contract details above before implementation; do not allow the
  client or CLI to set a competing contract.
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