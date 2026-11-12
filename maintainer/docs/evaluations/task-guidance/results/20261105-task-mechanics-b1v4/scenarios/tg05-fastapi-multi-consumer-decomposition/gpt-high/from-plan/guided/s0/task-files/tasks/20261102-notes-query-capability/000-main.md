# Notes query capability across API, client, and CLI

Add one supported notes-query capability across the public HTTP API, reusable
Python client, and CLI. Preserve existing unparameterized behavior and prove
the production CLI-to-service path.

## Requirements checklist

- [ ] Notes can be queried with bounded pagination, stable sorting, and
      optional text filtering through the public API, reusable client, and
      CLI. (Owner: combination of 010, 020, and 030.)
- [ ] The public API contract is stable before the client or CLI relies on it.
      (Owner: 010; enforced by subtask dependencies.)
- [ ] Existing unparameterized API and client behavior is preserved.
      (Owner: combination of 010 and 020.)
- [ ] The CLI-to-service capability is verified through the production client
      path, without a mock bypassing the client or service. (Owner: 030; the
      decisive end-to-end check.)
- [ ] Maintained documentation describes the supported behavior at the
      service, client, and CLI boundaries. (Owners: 010, 020, and 030.)

## Questions and decisions

- **Requirement question — public contract:** The request does not specify
  query parameter names, defaults, bounds, allowed sorting keys/directions,
  text-match semantics, or the exact definition of stable ordering. These
  choices affect the public contract and must be confirmed before consumers
  depend on it. Planning recommendation: use conventional pagination
  parameters, explicit sort key and direction, a text query parameter,
  bounded page size, and a deterministic tie-breaker; retain the existing
  bare-array response and unparameterized behavior. This recommendation is
  not approved contract.
- **Design question — decisive integration harness:** Select an automated
  method for starting or reaching a real service and invoking the installed
  CLI through `NotesClient.from_environment()`. It must exercise the real
  HTTP/service boundary rather than substitute a fake client or route.

## Supporting details

- The collection route is `GET /notes/` in `src/app/api/notes.py`; it returns
  `crud.get_all()` as a JSON array. SQLite/SQLAlchemy Core storage has
  `id`, `title`, and `description` columns (`src/app/db.py`).
- `NotesClient.list_notes()` currently makes `GET /notes/` with no query
  arguments. `from_environment()` creates an `httpx.Client` and reads
  `NOTES_API_URL` (`packages/notes_client/notes_client/client.py`).
- The CLI's `list` command calls `list_notes()` and prints `id: title`
  (`apps/notes_cli/cli.py`).
- Existing service tests use FastAPI `TestClient`; client and CLI tests use
  fakes. None of the inspected tests proves the real CLI-to-service path.
- Maintained user documentation is in the root `README.md`,
  `packages/notes_client/README.md`, and `apps/notes_cli/README.md`. No
  standalone notes-query specification currently exists.

## Subtasks

- [ ] tasks/20261102-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261102-notes-query-capability/020-client-query-support.md
- [ ] tasks/20261102-notes-query-capability/030-cli-query-support.md

## Implementation plan

Status: Draft

**Design:** Treat the public HTTP API, reusable Python package, and CLI as
separate compatibility boundaries. The API owns and documents the query
contract. The client exposes that contract without changing its no-argument
request. The CLI then exposes the client capability. Do not implement or
document consumer-facing parameter details until the API contract is
confirmed.

**Order logic:** Complete 010, including the decided contract, HTTP behavior,
focused verification, and service documentation, before 020 encodes that
contract in the package. Complete 020 before 030 adds CLI options. Each
subtask includes its own documentation and tests. The real CLI-to-service
check belongs to 030 because it verifies all three deliverables together.
Stop safely at any completed boundary; later consumers must not ship against
an unresolved or unimplemented API contract.

**Risks and way back:** Contract ambiguity can create incompatible behavior
across consumers, so keep the plan Draft until the public contract is
confirmed. The real-service test may require runtime or process setup; choose
an approach that proves the production path without weakening the boundary.
Changes are additive, but regressions to current unparameterized behavior
remain possible; pin that behavior with tests. Revert a subtask's changes to
roll back that boundary without rewriting prior behavior.

### Implementation decisions and open questions

- The API's parameter vocabulary, defaults, bounds, sort choices, matching
  semantics, and ordering tie-break remain undecided pending user
  confirmation. No client or CLI flag names are fixed before that decision.
- Preserve the existing unparameterized API response and client request.
- The public response shape for parameterized requests is not specified.
  Decide it as part of settling the public contract, with preservation of
  current unparameterized behavior as a constraint.
- Select the real-service integration harness during execution. It must run
  the CLI through the production client and a real service; tests that
  substitute the client or bypass the service are not decisive.

### Documentation

Update the maintained service, client, and CLI READMEs alongside the
behavior each owns. Document only the finalized supported contract. Do not
create a new specification page or add target-only behavior to user guidance
unless the final documentation structure demonstrates a need.

### Task checklist

- [ ] Resolve the public API contract before API implementation or consumer
      dependency.
- [ ] Complete 010: implement, verify, and document the API contract.
- [ ] Complete 020: add client support, verify compatibility, and document
      the client interface.
- [ ] Complete 030: add CLI support, prove the real production path, and
      document the CLI.
- [ ] Run the relevant test suites and record evidence in implementation
      notes.

### Requirement verification

- End-to-end capability: an automated check in 030 that invokes the real CLI
  through `NotesClient.from_environment()` against a real running service.
  This is the decisive evidence across CLI, client, HTTP, and service; mocked
  unit tests do not replace it.
- Contract and backward compatibility: focused public HTTP tests in 010
  cover the approved query conditions and unchanged unparameterized response;
  client tests in 020 verify argument transmission and the unchanged
  no-argument request.
- Documentation: inspect each maintained README against the implemented
  behavior and tests. The README must not claim unapproved or unimplemented
  behavior.
- Deliberately not covered: consumers other than this service, client, and
  CLI; concurrency and deployment environments not needed for the decisive
  integration path.
