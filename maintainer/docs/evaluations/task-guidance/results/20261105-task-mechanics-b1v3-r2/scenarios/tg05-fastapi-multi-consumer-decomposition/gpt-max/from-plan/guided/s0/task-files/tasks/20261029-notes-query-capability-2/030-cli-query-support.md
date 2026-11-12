# Add notes-query options to the CLI

Expose the settled notes-query capability through the CLI, preserve bare `notes list` behavior, and prove the production CLI-to-client-to-service path.

Parent Task: tasks/20261029-notes-query-capability-2/000-main.md
Depends On: tasks/20261029-notes-query-capability-2/020-client-query-support.md

## Requirements checklist

- [ ] Expose the agreed pagination, sorting, and optional filtering capability through the CLI.
- [ ] Preserve the existing behavior of bare `notes list`.
- [ ] Prove the production CLI-to-client-to-service path using the real service and client, without an injected client or mocked transport.
- [ ] Document the supported CLI options and compatibility behavior.

## Open questions

- **Requirement questions inherited from the API:** CLI options must reflect the finalized API contract and client interface; their available values and defaults cannot be decided independently.

## Supporting details

- **Facts:** The current `list` subcommand has no options and `list_command()` prints each note's ID and title.
- **Facts:** `main()` allows an injected client for tests; the current CLI fixture uses a fake client, so it does not cross the production client or service boundary.
- **Facts:** The client uses `NOTES_API_URL` to configure its HTTP base URL.
- **Constraint:** The decisive test must exercise the non-injected CLI path and real HTTP communication with the actual service.

## Execution plan
Status: Draft

The CLI owns user-facing argument parsing and display while delegating query semantics to the reusable client. Add CLI options corresponding to the finalized client/API contract and pass them through without inventing extra CLI defaults or behavior. Keep `notes list` with no options equivalent to the existing unparameterized listing and output.

Add focused CLI tests for option parsing, forwarding, and output. Also add the decisive integration test at `apps/notes_cli/tests/test_cli_integration.py`; run it with `pytest apps/notes_cli/tests/test_cli_integration.py -q`. The test must start or use the actual FastAPI service, configure `NOTES_API_URL`, and invoke the CLI entry point without supplying the injectable test client. Use the real production `NotesClient` and HTTP transport, and verify the query changes the returned notes as expected. Make its database setup isolated and repeatable while retaining the real service route and storage query path. Update the CLI README alongside the implemented behavior.

### Implementation decisions and open questions

- This task depends on the finalized API contract and client method in `tasks/20261029-notes-query-capability-2/010-api-query-contract.md` and `tasks/20261029-notes-query-capability-2/020-client-query-support.md`.
- CLI option spellings and argument defaults remain open until the API/client contract is approved.
- The integration check's service launcher must be available to the test environment; if the current environment lacks a suitable launcher, record and address that test-runtime dependency without replacing the real HTTP boundary.

### Documentation

- Update `apps/notes_cli/README.md` with the implemented options and a usage example based on the finalized contract.
- Document that bare `notes list` retains its current all-notes behavior.

### Task checklist

- [ ] Map the finalized client capability to CLI options and preserve the bare command.
- [ ] Implement CLI argument forwarding and output behavior.
- [ ] Add focused CLI tests for parsing, forwarding, and compatibility.
- [ ] Add and run the real CLI-client-service integration check.
- [ ] Update the CLI README.

### Requirement verification

- CLI behavior and compatibility: focused CLI tests verify supported options and unchanged bare-list handling.
- Production connection: `pytest apps/notes_cli/tests/test_cli_integration.py -q` runs the CLI without an injected client against a real service via `NOTES_API_URL`, validating the complete CLI → production client → HTTP → API → database path.

### Additional implementation verification

- Verify the integration test starts and cleans up its service process and isolated data even when assertions fail.