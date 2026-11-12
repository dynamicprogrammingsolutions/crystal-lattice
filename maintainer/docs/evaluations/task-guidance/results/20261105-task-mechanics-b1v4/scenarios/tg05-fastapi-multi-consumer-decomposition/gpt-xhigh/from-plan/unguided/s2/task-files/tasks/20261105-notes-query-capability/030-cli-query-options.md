# CLI: query options and production-path verification

Expose the approved notes-query capability through the CLI by passing options
to the real reusable client. Preserve the no-option invocation and prove the
CLI-to-service path with a real client transport and running service.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/010-api-query-endpoint.md
Depends On: tasks/20261105-notes-query-capability/020-client-query-parameters.md

## Requirements checklist

- [ ] The CLI exposes options corresponding to the approved query contract.
- [ ] The CLI passes options through `NotesClient` and does not implement
  filtering, sorting, or pagination itself.
- [ ] Invoking the list command without options preserves current behavior.
- [ ] CLI tests cover option mapping and no-option compatibility.
- [ ] An automated test traverses the real CLI entry point, real
  `NotesClient` HTTP transport, and a running notes service together and
  proves server-side pagination, sorting, and filtering.
- [ ] `apps/notes_cli/README.md` documents the supported options.

## Supporting details

- `apps/notes_cli/cli.py` defines the `list` subcommand and calls
  `NotesClient`; it currently prints each note's ID and title.
- The CLI tests inject a fake client and do not start a service.
- The service uses SQLite relative to its working directory. A live-service
  test needs isolated state and reliable process startup/teardown.

## Implementation plan

Status: Draft

### Design

Add CLI options corresponding to the approved API and client contract. Map
them to the real client's optional interface, leaving all query processing
to the service. Keep output rendering unchanged unless the approved response
contract requires otherwise.

The decisive integration test must invoke the CLI while using the real client
and real HTTP transport against a running instance of the real service.
Choose an isolated database and bounded readiness/cleanup strategy so the
test proves the production connection without depending on shared local
state.

### Order logic

This is the last implementation boundary: it depends on the approved API
(`010`) and client method (`020`). Add a focused CLI mapping test, then the
real client-to-service integration test, update the CLI README, and run the
CLI suite. The integration check is required even if its harness needs extra
setup; mocks cannot replace the required production path.

### Risks and the way back

- A CLI that performs query logic locally could appear correct with mocked
  results; the decisive test must demonstrate server-side behavior through
  the complete real path.
- A live service test can be flaky or contaminate shared database state;
  isolate its storage, bound startup/readiness waits, and always tear down
  the process.
- The CLI addition is additive; reverting it restores the existing list
  invocation without affecting API or client behavior.

### Implementation decisions and open questions

- CLI option names and their mapping follow the parent-approved public
  contract and client signature.
- The test harness technique is an implementation choice, but it must cross
  the real CLI, client transport, and service boundaries together.

### Documentation

- Update `apps/notes_cli/README.md` with supported options and an example in
  the same change as the CLI implementation.
- Keep documentation in the existing CLI README.

### Task checklist

- [ ] Confirm `010` and `020` are complete and their contract/interface is
  recorded.
- [ ] Add CLI options and pass them through the real client.
- [ ] Add a component test for option mapping and no-option behavior.
- [ ] Add an automated production-path test using the real CLI, client
  transport, and running service.
- [ ] Update the CLI README.
- [ ] Run the CLI suite and record the integration-test result.

### Requirement verification

- The decisive check invokes the CLI against a live notes service over real
  HTTP, constructs/uses the real reusable client, and asserts output that
  proves server-side filtering, sorting, and pagination together. This
  deliberately does not count a mocked-client component test as evidence of
  the client-to-service connection.
- Component tests separately prove argument mapping and the no-option
  regression. The installed console-script wrapper and hosted deployment are
  outside this automated test boundary unless separately requested.
