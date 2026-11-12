# Notes Query Capability

Add one notes-query capability across the public API, reusable Python client, and CLI, with bounded pagination, stable sorting, and optional text filtering. Preserve current unparameterized API and client behavior, and establish the public contract before consumer implementations rely on it.

## Requirements checklist

- [ ] The public notes collection API supports bounded pagination, stable sorting, and optional text filtering under a documented, stable contract.
- [ ] Unparameterized API requests retain the current JSON-array response behavior.
- [ ] The reusable Python client exposes the query capability while `list_notes()` without arguments retains its current behavior.
- [ ] The CLI exposes the same query capability through the reusable client.
- [ ] An automated check exercises the CLI through the production client-to-service path.
- [ ] Current supported API, client, and CLI behavior is documented with the changes.

## Subtasks

- [ ] `tasks/20261102-notes-query/010-api.md`
- [ ] `tasks/20261102-notes-query/020-client.md`
- [ ] `tasks/20261102-notes-query/030-cli.md`

## Questions and decisions

- The public contract must decide query parameter names, pagination model and defaults, maximum page bound, sorting fields and directions, and deterministic tie-break behavior before consumer implementation.
- Decide which note text fields are searched, how matching and empty filter values behave, and whether filtering is case-sensitive.
- Decide the response shape for parameterized requests while retaining the existing unparameterized JSON-array response. Avoid assuming a response envelope without contract approval.
- Decide whether invalid query values produce validation errors and the exact status/response contract; do not invent behavior for unspecified inputs.

## Supporting details

- The collection route is `GET /notes/`; it currently returns `crud.get_all()` directly as an array.
- The current CRUD query selects all notes without ordering, pagination, or filtering.
- `NotesClient.list_notes()` currently performs `GET /notes/` without query parameters and returns decoded JSON.
- The CLI currently provides `notes list`, printing each note’s ID and title through `NotesClient`.
- API, package, and CLI documentation owners are distinct. Existing documentation consists of the root `README.md`, `packages/notes_client/README.md`, and `apps/notes_cli/README.md`; there is no `docs/index.md`.
- Existing tests cover only basic collection shape, client list result type, and CLI output. No test currently crosses the real CLI-client-service boundary.

## Implementation plan

Status: Draft

### Design

Treat the API as the contract owner. First decide and implement query semantics at the collection endpoint and storage query, including a deterministic ordering rule so page boundaries remain stable. Keep an explicit compatibility path for requests with no query parameters so the current array result is preserved.

Once the API contract is tested, expose its query options through the independently maintained Python client without changing no-argument `list_notes()` behavior. Then let the CLI accept the same user-facing query options and delegate them to the production client. The CLI’s decisive integration evidence must traverse argument parsing, the real client HTTP transport, the FastAPI service, and its test database together; unit tests with a supplied mock client are supplementary only.

Update documentation in the subsystem that owns each behavior: root documentation for the HTTP API, client README for the Python interface, and CLI README for command usage. Keep newly documented claims aligned with the implemented, tested contract.

### Order, risks, and recovery

The API subtask blocks client work because the client must reflect a settled public contract. The client subtask blocks CLI integration because the CLI must use the reusable client, not implement HTTP behavior itself. The CLI integration check follows both, and is the decisive evidence for the complete production path. Each milestone can stop safely after its own boundary and tests pass.

The principal compatibility risk is changing the existing unparameterized array behavior or no-argument client result while adding pagination. Contract ambiguity around sorting, filters, bounds, and response shape is also a risk to all consumers; resolve it before implementation. Keep the changes additive and isolated by boundary so rollback can revert the affected subtask without unrelated package changes. If the contract requires an incompatible change, return to the user before proceeding.

### Implementation decisions and open questions

Resolve the query parameter names, pagination defaults and maximum, supported sort keys/directions and tie-breaker, searchable fields and matching semantics, parameterized response shape, and invalid-input behavior before implementation. These are public behavior decisions; this draft records them as open rather than choosing them.

### Documentation

Update the root `README.md`, `packages/notes_client/README.md`, and `apps/notes_cli/README.md` to describe only verified supported behavior. No new documentation page or directory is planned.

### Task checklist

- [ ] Settle and record the public query contract.
- [ ] Complete `tasks/20261102-notes-query/010-api.md`.
- [ ] Complete `tasks/20261102-notes-query/020-client.md`.
- [ ] Complete `tasks/20261102-notes-query/030-cli.md`.
- [ ] Run focused boundary tests and the real CLI-client-service integration test.
- [ ] Verify documentation and requirement evidence; record completion.

### Requirement verification

- API capability and unchanged no-parameter response: API tests send requests to the public `GET /notes/` route against the test database, covering pagination bounds, stable ordering, text filtering, combinations, and the exact unparameterized array contract. These tests do not establish client or CLI behavior.
- Client capability and compatibility: client tests exercise `NotesClient` against an HTTP boundary and check encoded query parameters plus the no-argument call/result. These tests do not prove service behavior.
- CLI capability and production connection: an integration test invokes the actual CLI entry/argument handling with its production `NotesClient`, configured to reach the test service over HTTP, and verifies the resulting queried notes. It must not inject a fake client or mock away transport/service behavior. This is the decisive cross-component check.
- Documentation: review the three maintained READMEs against the settled contract and tested supported behavior.

### Additional implementation verification

Run the focused API, client, and CLI test suites. Report any broader checks not run; routine checks do not replace the public-boundary evidence above.
