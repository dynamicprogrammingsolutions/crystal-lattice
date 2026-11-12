# Notes query capability across API, client, and CLI

Add one supported notes-query capability across the public HTTP API, reusable
Python client, and CLI. Preserve existing unparameterized behavior and prove
the production CLI-to-service path.

## Requirements checklist

- [ ] Notes support bounded pagination, stable sorting, and optional text
      filtering through the public API, reusable client, and CLI.
- [ ] The public API contract is stable before the client or CLI relies on it.
- [ ] Existing unparameterized API and client behavior is preserved.
- [ ] The CLI-to-service capability is verified through the production client
      path, without a mock bypassing the client or service.
- [ ] Maintained documentation describes the supported behavior at the
      service, client, and CLI boundaries.

## Questions and decisions

- **Requirement question — public contract:** Query names, defaults, bounds,
  sort keys and directions, text-match semantics, stable-ordering definition,
  and parameterized response shape are unspecified. These choices affect the
  public contract and need confirmation before consumers rely on them.
  Recommendation only: use conventional pagination parameters, explicit sort
  key and direction, a text query parameter, bounded page size, and a
  deterministic tie-breaker; retain the current bare-array response and
  unparameterized behavior. This recommendation is not approved behavior.
- **Design question — integration harness:** Choose an automated way to invoke
  the CLI through `NotesClient.from_environment()` against a real service.
  It must cross the real HTTP/service path rather than substitute a client or
  route.

## Supporting details

- `GET /notes/` in `src/app/api/notes.py` returns all rows as a JSON array.
  SQLite/SQLAlchemy storage has `id`, `title`, and `description` columns.
- `NotesClient.list_notes()` currently requests `/notes/` without query
  parameters. `from_environment()` creates an `httpx.Client` and reads
  `NOTES_API_URL`.
- The CLI's `list` command calls `list_notes()` and prints `id: title`.
- Current service tests use FastAPI `TestClient`; client and CLI tests use
  fakes. None proves the real CLI-to-service path.
- Maintained user documentation is in the root README and the client and CLI
  READMEs. There is no standalone notes-query specification.

## Subtasks

- [ ] tasks/20261102-notes-query-capability-3/010-api-query-contract.md
- [ ] tasks/20261102-notes-query-capability-3/020-client-query-support.md
- [ ] tasks/20261102-notes-query-capability-3/030-cli-query-support.md

## Implementation plan

Status: Draft

**Design:** Treat the HTTP API, reusable Python package, and CLI as separate
compatibility boundaries. The API owns the query contract; the client exposes
that contract without changing its no-argument request; the CLI exposes the
client capability. Do not commit consumer-facing parameter details until the
API contract is confirmed.

**Order logic:** Complete 010, including contract, HTTP behavior, verification,
and service documentation, before 020 encodes the contract. Complete 020
before 030 adds CLI options. Each subtask owns focused tests and documentation.
The decisive real-service CLI check belongs to 030 because it verifies all
three deliverables together. Stop safely at each completed boundary; later
consumers must not rely on an unresolved or unimplemented contract.

**Risks and way back:** Contract ambiguity risks incompatible behavior across
consumers, so keep the plan Draft until the contract is confirmed. A test
harness that bypasses the production client or service would not prove the
required path. Pin current unparameterized behavior with tests. Each boundary
can be rolled back independently by reverting its additive implementation and
documentation.

### Implementation decisions and open questions

- Confirm query vocabulary, defaults, bounds, sort choices, filtering
  semantics, ordering tie-break, and parameterized response shape before
  implementation or consumer dependence.
- Preserve current unparameterized API response and client request.
- Select a real-service integration harness during execution; it must exercise
  the CLI, production client, HTTP transport, and service together.

### Documentation

Update the maintained service, client, and CLI READMEs alongside their
implemented behavior. Document only the finalized contract; do not create a
specification page unless implementation establishes a need.

### Task checklist

- [ ] Resolve and implement the public API contract in 010.
- [ ] Add client support, compatibility tests, and documentation in 020.
- [ ] Add CLI support, real-path proof, and documentation in 030.
- [ ] Run relevant suites and record evidence in implementation notes.

### Requirement verification

- API contract and compatibility: HTTP tests in 010 cover approved query
  conditions and unchanged unparameterized response.
- Client compatibility: tests in 020 verify query transmission and unchanged
  no-argument request.
- Full capability: an automated check in 030 invokes the real CLI through
  `NotesClient.from_environment()` against a real running service and asserts
  a queried result. Mocked unit tests do not replace this evidence.
- Documentation: inspect each maintained README against implemented and
  tested behavior.
- Deliberately not covered: consumers outside this service, client, and CLI,
  or deployment environments not required by the decisive integration path.