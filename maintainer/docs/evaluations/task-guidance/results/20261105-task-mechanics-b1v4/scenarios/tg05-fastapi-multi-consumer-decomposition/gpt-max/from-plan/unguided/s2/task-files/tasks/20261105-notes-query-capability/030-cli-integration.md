# CLI Notes Query

Expose the notes-query capability through `notes list` and verify the real CLI-to-service path.

Parent Task: `tasks/20261105-notes-query-capability/000-main.md`

Depends On: `tasks/20261105-notes-query-capability/020-python-client.md`

## Requirements checklist

- [ ] `notes list` accepts user-facing options for the approved pagination, sorting, and optional text-filter capability.
- [ ] The CLI uses the reusable client rather than implementing its own HTTP behavior.
- [ ] A decisive integration check exercises the production CLI-to-client-to-service path.
- [ ] CLI documentation describes the supported query options.

## Supporting details

- The CLI currently offers `notes list`, prints each note's ID and title, and calls `NotesClient.list_notes()`.
- `main()` allows client injection, which is useful for component tests but does not prove the real HTTP transport and service connection.
- The actual service route and reusable client are separate runtime components; at least one check must exercise them together through the CLI.

## Implementation plan

Status: Draft

After the client exposes the approved API contract, add corresponding options to the `list` subcommand and pass their values through `NotesClient.list_notes()`. Preserve existing invocation with no options. Add focused CLI parsing/rendering tests as useful, plus a decisive integration test invoking the CLI with the real reusable client, HTTP transport, and notes service. Document the CLI usage in its README.

This deliverable depends on the client so the CLI stays a consumer rather than a second API implementation. A mocked-client test cannot replace the full-path check; if the integration environment is unavailable, retain the requirement as unverified and report the blocker.

### Implementation decisions and open questions

- User-facing flag names and values follow the approved API contract and client interface; no independent CLI query semantics are approved.
- Determine the integration test's service/transport setup while implementing, without bypassing the production path.

### Documentation

Update `apps/notes_cli/README.md` with the implemented `notes list` query options and examples.

### Task checklist

- [ ] Add `notes list` options mapped to the client interface.
- [ ] Preserve the invocation with no query options.
- [ ] Add CLI component tests and the real CLI-to-client-to-service integration check.
- [ ] Update CLI README.

### Requirement verification

- Requirement 1: Invoke `notes list` with the approved option combinations and assert resulting output against service data.
- Requirement 2: Inspect and test that CLI dispatch calls the reusable client's `list_notes()` rather than making a separate HTTP request.
- Requirement 3: Run an integration check that invokes the CLI and crosses the real client transport into the running/in-process notes service. Mocked-client tests do not satisfy this requirement.
- Requirement 4: Review `apps/notes_cli/README.md` against the implemented options and behavior.

### Additional implementation verification

Run focused CLI tests and the production-path integration test; report unavailable infrastructure or collection failures as verification gaps.