# 030 — CLI query support and production-path proof

Expose the stabilized notes-query contract through `notes list` and verify
the actual CLI-to-service path through the production reusable client.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md, tasks/20261105-notes-query-capability/020-client-query-support.md

## Requirements checklist

- [ ] `notes list` exposes options matching the API contract and passes them
  through the reusable client.
- [ ] Existing output behavior remains compatible when query options are
  absent.
- [ ] The CLI README documents the supported options alongside their
  implementation.
- [ ] A decisive automated check invokes the real CLI through the production
  client transport against a real running notes service and observes
  pagination, stable sorting, and filtering together.

## Questions and decisions

- CLI option names and allowed values follow the contract established in
  subtask `tasks/20261105-notes-query-capability/010-api-query-contract.md`.
- Decided at planning: run the decisive check against a real uvicorn process
  started from a fresh temporary working directory (the service's SQLite
  path is CWD-relative, so this isolates its database), with both packages
  installed editable so the production `notes` console script and the
  production `NotesClient` transport are exercised. Do not waive this check
  or replace a component with a mock or in-process transport.

## Supporting details

- `notes list` currently prints one `{id}: {title}` line per note.
- `main(argv, client)` supports client injection for unit tests and otherwise
  constructs the client through `NotesClient.from_environment()`.
- Existing CLI tests inject a fake client; they can verify flag parsing and
  output but cannot satisfy the real-path requirement.
- The repository currently has no declared service-server dependency; the
  service runs through `uvicorn app.main:app` with `PYTHONPATH` including
  `src`.
- `NOTES_API_URL` selects the service base URL for
  `NotesClient.from_environment()`.

## Implementation plan

Status: Draft

After subtasks 010 and 020 are complete, add CLI options that mirror the
stabilized API contract and pass only supplied options to the client. Keep
default output unchanged. Add focused CLI tests, plus the required
integration test that starts a real notes service, seeds it through the
public API, invokes the CLI using its normal production-client path, and
asserts output demonstrating filtering, sorting, and pagination. Update the
CLI README.

Risk and rollback: a fake-only test could conceal a broken production
connection, and changed defaults could alter existing CLI output. Keep the
real-path check mandatory, retain the no-option output regression, and
revert this additive CLI subtask independently if either fails.

### Implementation decisions and open questions

- The CLI mirrors the finalized contract; it does not establish new query
  semantics.
- The integration check crosses a real service boundary using the production
  client transport: seed four notes through `POST /notes/` including two
  with an identical title to prove the `id` tie-break, then run
  `NOTES_API_URL=http://127.0.0.1:<port> notes list --q note --sort title --order asc --limit 2 --offset 0`
  asserting exact stdout, plus an `--offset 1` second page and a flagless
  run returning all seeded rows.
- Proposed (fixed when this Draft plan is approved): CLI flag names mirror
  the API parameters (`--limit --offset --sort --order --q`).
- Keep the existing line output format unless the approved contract requires
  otherwise.

### Documentation

- Update `apps/notes_cli/README.md` in place with options and an example.

### Task checklist

- [ ] Confirm API and client subtasks 010 and 020 are complete.
- [ ] Add CLI options and pass-through behavior while preserving defaults.
- [ ] Test parsing, forwarding, and existing output behavior.
- [ ] Implement and run the real CLI/client/service integration check.
- [ ] Update the CLI README.
- [ ] Run focused service, client, and CLI suites.

### Requirement verification

- Option parsing, pass-through, and default output: CLI tests with an
  injected client. These are supporting component-level evidence only.
- Production path: automated invocation of the real CLI through the
  production client transport against a real running service, seeded and
  queried through public HTTP behavior; assertions demonstrate filtering,
  sorting, and pagination in the CLI output.
- Documentation: review the CLI README against the implemented options.