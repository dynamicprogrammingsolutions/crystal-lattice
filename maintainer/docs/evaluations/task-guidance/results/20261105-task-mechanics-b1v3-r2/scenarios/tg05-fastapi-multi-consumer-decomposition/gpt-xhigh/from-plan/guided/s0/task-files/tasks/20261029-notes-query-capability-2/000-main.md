# Add notes-query capability across API, client, and CLI

Add bounded pagination, stable sorting, and optional text filtering to the notes service and its separately maintained Python client and CLI, while preserving their current unparameterized behavior.

## Requirements checklist

- [ ] The public API exposes a stable, documented query contract for bounded pagination, stable sorting, and optional text filtering before client or CLI consumers rely on it.
- [ ] `GET /notes/` without query parameters preserves its current response behavior.
- [ ] The reusable Python client exposes the agreed query capability and preserves the current no-argument `list_notes()` behavior.
- [ ] The CLI exposes the agreed query capability, preserves bare `notes list` behavior, and proves the production CLI-to-client-to-service path.

## Scope

- Own the public API contract and its implementation in the service.
- Carry that contract through the reusable client and CLI in dependency order.
- Keep focused tests and user guidance with the boundary they describe.
- Exclude unrelated CRUD changes and unrelated documentation restructuring.

## Open questions

- **Requirement questions:** Which pagination parameters and semantics are required (for example, offset-based or page-based), what are their defaults, and what maximum page size applies?
- **Requirement questions:** Which sort fields and directions are supported, what is the default ordering, and what deterministic tie-break behavior defines stable results?
- **Requirement questions:** Which note text fields does filtering search, and what matching semantics apply (for example, case sensitivity and substring versus exact matching)?
- **Requirement questions:** What response shape and metadata, if any, does a parameterized API request return?

## Supporting details

- **Facts:** The collection route currently returns all notes as a JSON array; the client makes an unparameterized `GET /notes/` call and returns decoded JSON; bare `notes list` prints every note.
- **Facts:** Existing client and CLI tests use test doubles. The API test fixture uses FastAPI `TestClient`; there is not yet a test proving the real CLI-to-client-to-service path.
- **Facts:** The root README describes the API, and the client and CLI each have package READMEs. There is no `docs/index.md`.
- **Recommendation (unapproved):** Consider offset plus bounded page size, ascending ID as the default stable order with ID as a tie-breaker, and case-insensitive substring matching over title and description. These choices remain open for approval.

## Execution plan
Status: Draft

The API owns the public query contract, including bounds, defaults, supported sort behavior, filtering semantics, and the parameterized response shape. Finalize and implement that contract at the API boundary before relying consumers are implemented. Preserve the existing no-parameter collection response exactly. The client should translate its agreed public arguments to the HTTP query without changing its no-argument behavior. The CLI should expose the agreed capability through the client, while bare `notes list` retains its current behavior.

Use route-level service tests for API behavior, focused client and CLI tests for argument handling and compatibility, and one full-path CLI integration check that uses the production environment-based client against a real running service. The decisive integration check must not inject a client or mock HTTP transport. Invoke it as `pytest apps/notes_cli/tests/test_cli_integration.py -q`; that test should launch/use the service and invoke the CLI entry point without an injected client, supplying its configured API URL through `NOTES_API_URL`. Ensure service data is isolated and repeatable without replacing the real API, client, or transport boundary.

Execute the API, client, then CLI deliverables in order. The API contract must be resolved before the client depends on it; the CLI depends on the client interface. Update each maintained README in the same reviewed change as the behavior it describes.

### Implementation decisions and open questions

- Resolve the requirement questions above before treating the contract as settled or implementing dependent consumers.
- The pagination model, query names, filter matching rules, result shape, supported sorting, and defaults are intentionally not decided by this draft.
- The recommendation in Supporting details is not an approved requirement or implementation decision.

### Documentation

- Update the root README with the supported public API query contract and compatibility behavior.
- Update `packages/notes_client/README.md` with client arguments and no-argument behavior.
- Update `apps/notes_cli/README.md` with CLI options and the unchanged bare-list behavior.
- Do not create a new documentation hierarchy unless the agreed documentation approach requires it.

### Task checklist

- [ ] Complete API contract and implementation in `tasks/20261029-notes-query-capability-2/010-api-query-contract.md`.
- [ ] Complete reusable client support in `tasks/20261029-notes-query-capability-2/020-client-query-support.md`.
- [ ] Complete CLI support and production-path evidence in `tasks/20261029-notes-query-capability-2/030-cli-query-support.md`.

### Requirement verification

- API query behavior and unparameterized compatibility: route-level tests through the FastAPI service and its database path cover bounds, sorting, filtering, defaults, and the unchanged no-parameter response.
- Client capability and no-argument compatibility: client tests cover query forwarding and the existing no-argument return behavior; the full-path CLI integration check also exercises the real client against the service.
- CLI capability, compatibility, and production connection: `pytest apps/notes_cli/tests/test_cli_integration.py -q` launches or uses the real service and invokes the CLI without an injected client, crossing CLI, production client, HTTP transport, and API together.

### Additional implementation verification

- Run the focused API, client, and CLI suites, then the broader available suite.
- Verify the full-path test is repeatable and isolated despite the service's current SQLite file-backed database configuration.