# Add CLI query options and prove the production client-to-service path

Expose the agreed query capability as `notes list` options, preserve bare
`notes list` behavior, and prove the full production path — real CLI through
`NotesClient.from_environment()` against a real running service — with a
decisive end-to-end check.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On:
- tasks/20261029-notes-query-capability/010-api-query-contract.md (the
  public contract this CLI consumes)
- tasks/20261029-notes-query-capability/020-client-query-support.md (the
  client arguments this CLI passes through)

## Requirements checklist

- [ ] R6. `notes list` supports the capability through options that map to
      the client's contract arguments, and a bare `notes list` preserves
      current output behavior.
- [ ] R8. A decisive check runs the real CLI through the production client
      path — `NotesClient.from_environment()` with `NOTES_API_URL` pointing
      at a real running service — and verifies that the printed output
      reflects the requested pagination, sorting, and filtering end to end.
- [ ] CLI portion of R1 and R9: the CLI holds no query logic of its own, and
      `apps/notes_cli/README.md` documents the new options in the same
      change as the behavior.

## Supporting details

- `apps/notes_cli/cli.py` has a single `list` subparser; `list_command`
  prints `f"{note['id']}: {note['title']}"`; `main` uses
  `NotesClient.from_environment()` unless a client is injected. Console
  script: `notes = notes_cli.cli:main`.
- Current CLI tests (`apps/notes_cli/tests/test_cli.py`) inject a fake
  client, so they do not traverse the production client-to-service path;
  the injected-fixture test is not acceptable evidence for R8.
- The fake client fixture returns `[{"id": 1, "title": "First"}]` and
  remains suitable for argument-mapping component tests only.
- Importing `app.db` creates a SQLite file `notes.db` in the current working
  directory, so the decisive check must isolate its working directory (for
  example a temporary directory) to avoid clobbering or depending on a
  developer database.
- `apps/notes_cli/README.md` currently documents only `notes list` printing
  every note; that is the documentation to update.

## Execution plan

Status: Draft

Implementation:

1. Add options to the `list` subparser mapping to the client arguments from
   020 (names per the resolved contract). Pass them through to
   `client.list_notes(...)`; add no CLI-side query logic, defaults, or
   validation beyond argument parsing.
2. Keep a bare `notes list` calling `list_notes()` with no arguments so
   output behavior is unchanged.
3. Component tests (injected fake client): each option maps to the correct
   client argument; a bare invocation passes no arguments and output
   formatting is unchanged.
4. Decisive production-path check (R8): an integration test that
   - starts the real FastAPI app as a real HTTP server (for example uvicorn
     on an ephemeral port) with an isolated temporary working directory,
   - seeds notes through the public API so the expected result set is known,
   - sets `NOTES_API_URL` to the running server,
   - invokes the production entry point `main(argv)` (the same code path the
     `notes` console script runs) so `NotesClient.from_environment()` builds
     the real `httpx` client,
   - asserts the printed lines exactly reflect the requested pagination,
     ordering, and filtering through CLI → client → HTTP → app → database in
     one run.
   Per-side tests in 010, 020, and the component tests above do not
   substitute for this check, and it may not be skipped or made conditional
   on harness convenience.
5. Update `apps/notes_cli/README.md` with the new options and preserved bare
   behavior in the same change.

Verification:

- R6 → the component tests in step 3.
- R8 → the integration check in step 4, using realistic public paths only
  (no test-only client injection, no mocked transport).
- R1 (end to end) → the same run confirms one capability working across CLI,
  client, and service through real components.

### Implementation decisions and open questions

- No new material decisions anticipated; option names follow the resolved
  contract. If the check cannot start a real server in the test
  environment, stop and report rather than substituting a mocked transport.

### Documentation

- `apps/notes_cli/README.md`: document the `notes list` options and the
  unchanged bare-command behavior.

### Task checklist

- [ ] Add `notes list` options mapped to the client arguments.
- [ ] Preserve bare `notes list` behavior.
- [ ] Add option-mapping and bare-behavior component tests.
- [ ] Add the decisive production-path integration check.
- [ ] Update `apps/notes_cli/README.md`.

### Requirement verification

- R6: component tests with an injected client prove option mapping and
  unchanged bare behavior at the CLI boundary.
- R8: the named decisive check is the production-path integration test of
  step 4, which traverses the real components together; it is the evidence
  for the parent's R8 and the end-to-end confirmation of R1.

### Additional implementation verification

- Run the `apps/notes_cli/tests` suite and confirm clean collection and
  exit, including the server-based check.
- Confirm the temporary working directory and server are cleaned up and no
  stray `notes.db` remains in the repository.
