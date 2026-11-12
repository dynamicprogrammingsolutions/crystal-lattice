# Notes query capability across API, client, and CLI

Add one supported notes-query capability across the public HTTP API, reusable
Python client, and CLI. Preserve existing unparameterized behavior and prove
the production CLI-to-service path.

## Requirements checklist

- [ ] The public API, reusable client, and CLI support bounded pagination,
      stable sorting, and optional text filtering. (Owner: combination of
      010, 020, and 030.)
- [ ] The public API contract is established before the client or CLI depends
      on it. (Owner: 010; enforced by task dependencies.)
- [ ] Existing unparameterized API and client behavior is preserved.
      (Owners: 010 and 020.)
- [ ] An automated check proves the query path through the real CLI,
      production client, and notes service. (Owner: 030.)
- [ ] Maintained documentation describes the supported behavior at the
      service, client, and CLI boundaries. (Owners: 010, 020, and 030.)

## Questions and decisions

- **Requirement question — public contract:** Query names, defaults, bounds,
  sorting choices, text-match semantics, deterministic ordering, and the
  parameterized response shape are unspecified. Resolve and document these
  before consumer work. Recommendation only: use conventional pagination
  parameters, an explicit sort key and direction, a text query, a bounded
  page size, and a deterministic tie-breaker. Preserve the existing response
  and behavior for requests without parameters. This recommendation is not
  approved contract.
- **Design question — integration harness:** Choose an automated method that
  invokes the real CLI and production `NotesClient` against a real running
  service. It must not substitute a fake client or bypass the HTTP/service
  boundary.

## Supporting details

- `GET /notes/` in `src/app/api/notes.py` currently returns all notes as a
  JSON array through `crud.get_all()`. The SQLite table has `id`, `title`,
  and `description` columns in `src/app/db.py`.
- `NotesClient.list_notes()` currently makes an unparameterized request to
  `/notes/`. `from_environment()` creates an `httpx.Client` and reads
  `NOTES_API_URL`.
- The CLI's `list` command calls `list_notes()` and prints `id: title`.
- Existing service tests use FastAPI `TestClient`; client and CLI tests use
  fakes. The inspected tests do not prove the real CLI-to-service path.
- Maintained user documentation lives in the root `README.md`,
  `packages/notes_client/README.md`, and `apps/notes_cli/README.md`.

## Subtasks

- [ ] tasks/20261102-notes-query-capability-2/010-api-query-contract.md
- [ ] tasks/20261102-notes-query-capability-2/020-client-query-support.md
- [ ] tasks/20261102-notes-query-capability-2/030-cli-query-support.md

## Implementation plan

Status: Draft

**Design:** Treat the HTTP API, reusable Python client, and CLI as distinct
compatibility boundaries. The API owns and documents the public query
contract. The client exposes that contract without changing its
no-argument request. The CLI exposes the client capability. Query names and
semantics remain undecided until the public contract is confirmed; do not
encode them in consumer interfaces beforehand.

**Order logic:** Complete 010 first, including the confirmed contract, HTTP
behavior, focused verification, and API documentation. Then complete 020 so
the client can depend on a stable API; complete 030 after the client is
available. The end-to-end check belongs to 030 because it verifies all
boundaries together. Work can stop after a completed boundary, but later
consumers must not rely on an unresolved or unimplemented API.

**Risks and way back:** Contract ambiguity can create incompatible behavior
across all three consumers, so keep this plan Draft until the public contract
is confirmed. A test that substitutes the client or service can miss
production integration failures; retain the real CLI-to-service check even
if harness setup is inconvenient. Additive query support can still regress
unparameterized callers, so pin that behavior with tests. Revert the affected
subtask's additive changes to roll back that boundary.

### Implementation decisions and open questions

- The query vocabulary, defaults, bounds, sort choices, filter semantics,
  stable-order rule, and parameterized response shape are unresolved. The
  recommendation in the questions section is not an approved contract.
- Preserve existing unparameterized API behavior and the client's
  no-argument request.
- Select a real-service integration harness during execution. It must invoke
  the production CLI and client across the actual HTTP/service boundary.

### Documentation

Update the maintained service, client, and CLI READMEs alongside the
behavior each owns. Document only finalized supported behavior. Do not add a
standalone specification or target-only user guidance unless implementation
reveals a concrete need.

### Task checklist

- [ ] Resolve the public API contract before implementation or consumer
      dependencies.
- [ ] Complete 010: implement, verify, and document the API contract.
- [ ] Complete 020: add client support, verify compatibility, and document
      the client interface.
- [ ] Complete 030: add CLI support, prove the production path, and document
      the CLI.
- [ ] Run relevant test suites and record evidence in implementation notes.

### Requirement verification

- Capability and API compatibility: focused HTTP tests in 010 cover the
  confirmed query conditions and unchanged unparameterized response.
  Recording-transport tests in 020 prove argument mapping and preservation of
  the no-argument request.
- Production path: an automated subprocess integration test in 030 invokes
  the real CLI with finalized query arguments, configures `NOTES_API_URL` for
  a real running notes service, and asserts the returned CLI output. It
  deliberately does not use the CLI's injected fake-client seam.
- Documentation: each maintained README describes only tested, implemented,
  and approved behavior.
- Deliberately not covered: consumers outside this service, client, and CLI;
  deployment or concurrency scenarios not needed to prove the query path.