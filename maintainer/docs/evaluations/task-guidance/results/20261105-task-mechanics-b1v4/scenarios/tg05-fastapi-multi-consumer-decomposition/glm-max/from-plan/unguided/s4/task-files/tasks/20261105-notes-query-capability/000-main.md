# Notes Query Capability

Add one supported notes-query capability across the public API, reusable Python client, and CLI.

## Requirements checklist

- [ ] The public API, reusable client, and CLI support bounded pagination, stable sorting, and optional text filtering.
- [ ] Requests without query parameters preserve the current API JSON-array response and the client's unparameterized `list_notes()` behavior.
- [ ] The public query contract is decided and held stable before the client and CLI depend on it.
- [ ] The CLI capability is verified across the production CLI-to-client-to-service path.

## Subtasks

- [ ] `tasks/20261105-notes-query-capability/010-api-contract.md`
- [ ] `tasks/20261105-notes-query-capability/020-python-client.md`
- [ ] `tasks/20261105-notes-query-capability/030-cli-integration.md`

## Supporting details

- The collection route is `GET /notes/` and currently returns all notes as a JSON array. Its implementation delegates to `crud.get_all()`.
- The reusable `notes-client` package currently exposes `NotesClient.list_notes()` without arguments and returns the decoded response body.
- The CLI's `list` command currently prints each note's ID and title through `NotesClient.list_notes()`.
- The API, client, and CLI have separate READMEs; update maintained user-facing documentation where each capability is owned.
- The CLI can receive an injected client in `main()`, but that seam alone does not prove the real client-to-service connection. The decisive CLI evidence must exercise the actual components together using the service and HTTP transport.

## Implementation plan

Status: Draft

### Design

Treat the public HTTP collection query as the source contract. Decide its parameter names, accepted values, bounds, filtering semantics, and parameterized response shape before client or CLI consumers rely on it. The contract must define deterministic ordering, including how ties are resolved. Do not infer these public behaviors from the current database implementation.

Add the API behavior at the collection route and database query boundary. Preserve the existing no-parameter response as a JSON array. Extend the reusable client with optional query arguments that map directly to the approved HTTP contract; calling `list_notes()` with no arguments must retain its current behavior. Extend `notes list` with corresponding user-facing options and have it call the reusable client rather than duplicating HTTP behavior.

Deliver the service, package, and CLI work as distinct compatibility boundaries, ordered by dependency: API contract first, reusable client second, then CLI. The CLI's decisive integration check must traverse the actual CLI, reusable client, HTTP transport, and service; component tests with the client mocked do not prove that connection.

### Risks and recovery

- Inconsistent or ambiguous query semantics can become a public compatibility problem once package and CLI users depend on them. Resolve the contract questions below before implementing consumers.
- Changing the no-parameter route or client result could break existing callers. Keep that path unchanged and test it explicitly.
- A mocked CLI test could miss broken serialization or route behavior. Retain a test crossing the production path; if it cannot run in the test harness, report the gap rather than treating unit tests as equivalent evidence.
- Changes are additive and can be reverted by removing the query support while retaining the original unparameterized collection behavior.

### Order and stopping points

First settle the public contract and implement the API; this is the prerequisite for downstream work and can be reviewed as a stable milestone. Then add client support against that contract and verify package compatibility. Finally add CLI options and the full-path integration evidence. Each consumer milestone depends on the preceding contract boundary, preventing consumers from independently defining query semantics.

### Implementation decisions and open questions

- Requirement questions: What are the public parameter names and pagination model? What are the bounds and invalid-input behavior? Which sort fields and directions are supported, and what deterministic tie-breaker applies? Which note text fields are searched, and is matching case-sensitive? What response shape is returned for parameterized requests?
- These questions affect the public contract and must be resolved before implementation; no defaults are approved by this task plan.
- Local implementation choices such as query construction and test fixtures remain open to the implementer so long as the approved contract and verification boundaries are preserved.

### Documentation

Update the root service README, `packages/notes_client/README.md`, and `apps/notes_cli/README.md` with the current supported query behavior at their respective audiences. Keep documentation changes with the implementation that makes each claim true.

### Task checklist

- [ ] Resolve and record public query contract decisions before consumer work.
- [ ] Complete API implementation and focused API verification.
- [ ] Complete reusable client implementation and compatibility verification.
- [ ] Complete CLI implementation and production-path integration verification.
- [ ] Update service, client, and CLI documentation.
- [ ] Run focused affected tests and record outcome.

### Requirement verification

- Requirement 1: Exercise pagination, sorting, filtering, and their supported combinations through the public API and through CLI invocation across the real client and service. This deliberately does not prescribe unapproved parameter names, limits, or matching semantics; settle those first.
- Requirement 2: Verify `GET /notes/` without parameters still returns the current JSON array, and verify `NotesClient.list_notes()` without arguments retains its behavior.
- Requirement 3: Record the approved parameter, validation, ordering, filtering, and response-shape contract before implementing client or CLI dependencies; verify consumer requests and results against that contract.
- Requirement 4: Run an integration test that invokes the CLI against the real notes service through the reusable client's real HTTP transport. A mocked-client CLI unit test is supplementary, not decisive.

### Additional implementation verification

Run the focused API, client, and CLI test suites after their respective changes. Report tests that are unavailable or fail to collect as gaps, not successful evidence.