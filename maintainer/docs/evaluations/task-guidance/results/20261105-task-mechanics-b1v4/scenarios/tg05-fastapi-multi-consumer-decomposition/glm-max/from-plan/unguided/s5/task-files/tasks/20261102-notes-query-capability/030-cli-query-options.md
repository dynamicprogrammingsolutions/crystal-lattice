# 030 — CLI: `notes list` query options with end-to-end proof

Add the query options to the `notes list` command and prove the production
client-to-service path with one automated end-to-end check.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On:
tasks/20261102-notes-query-capability/010-api-query-contract.md and
tasks/20261102-notes-query-capability/020-client-query-parameters.md (the
CLI forwards to the client method added by
`tasks/20261102-notes-query-capability/020-client-query-parameters.md` against
the contract frozen by
`tasks/20261102-notes-query-capability/010-api-query-contract.md`).

## Requirements checklist

- [ ] L1. `notes list` accepts options corresponding to the approved query
      contract and forwards them through `NotesClient.list_notes()`.
- [ ] L2. The end-to-end check uses the production path only: the CLI code
      path with `NotesClient.from_environment()` (real `httpx` client), a
      real HTTP server, and the real service. No query-capability test
      double participates in it.
- [ ] L3. One automated scenario exercises pagination, sorting, and filtering
      together (R6 in
      `tasks/20261102-notes-query-capability/000-main.md`): a live FastAPI
      service on `127.0.0.1` at an
      ephemeral port, seeded through the public API, invoked with the
      approved CLI options, and stdout asserted to contain exactly the
      expected page in the expected order.

- [ ] L4. The CLI is runnable as distributed: `notes_cli` is importable in
      its packaged layout and the runtime dependency on `notes-client` is
      declared, so the production entry point works.

## Questions and decisions

- CLI option names and mapping depend on the approved HTTP/client contract
  (Q1–Q5 in `tasks/20261102-notes-query-capability/000-main.md`). Do not add
  consumer options before
  `tasks/20261102-notes-query-capability/010-api-query-contract.md` and
  `tasks/20261102-notes-query-capability/020-client-query-parameters.md`
  complete.

## Supporting details

- CLI today: `list_command(client)` prints `{id}: {title}` per note;
  `main()` builds an argparse parser with a bare `list` subcommand and
  selects `NotesClient.from_environment()` unless a client is injected
  (`apps/notes_cli/cli.py:6-17`). `NOTES_API_URL` selects the service.
- Existing CLI tests inject a stub client
  (`apps/notes_cli/tests/conftest.py`); they can verify parsing and printing
  but cannot prove the production path — that is exactly why L3 exists and
  why it may not be replaced by a mock.
- Packaging defects (verified baseline): `apps/notes_cli/cli.py` is a flat
  module, but `[project.scripts]` targets `notes_cli.cli:main`
  (`apps/notes_cli/pyproject.toml`) and no `notes_cli` package directory
  exists, so the declared console script cannot work and
  `from notes_cli.cli import main` fails. The CLI also declares no
  dependencies although it imports `notes_client` at runtime. These are in
  scope for this child: the end-to-end check imports the real module layout,
  and leaving the entry point broken would hide product defects behind an
  in-process test.
- Baseline test status (verified): `apps/notes_cli/tests/test_cli.py` calls
  `list_command` without importing it and fails with `NameError`; the CLI
  boundary currently has no passing evidence.
- `uvicorn` is not currently a dependency anywhere; the live server needs it
  in the CLI package's test/development dependencies.
- The service app (`app.main:app`) configures `sqlite:///./notes.db` at
  import time. Run the service in a subprocess whose working directory is a
  per-test temporary directory, so the database is configured there before
  the app imports and repository state remains untouched.
- Seeding through the public API (`POST /notes/` via the real client/HTTP)
  keeps the scenario product-real; no test-only data shortcuts.

## Implementation plan

Status: Draft

### Design

After
`tasks/20261102-notes-query-capability/010-api-query-contract.md` and
`tasks/20261102-notes-query-capability/020-client-query-parameters.md`
complete, `main()` gains options corresponding to the approved contract on
the `list` subcommand; `list_command()` forwards them to
`client.list_notes(...)`. Keep the CLI thin at its edge and use the service
as the authority for query semantics.

The end-to-end test starts `uvicorn app.main:app` as a subprocess from a
per-test temporary working directory, with `src` on `PYTHONPATH`, and uses
an available loopback port. The process imports the service only after
starting in that directory, isolating its relative SQLite database. The test
waits for the service to become ready, points `NOTES_API_URL` at it, seeds
notes through HTTP, then invokes `main([...])` in-process without injecting a
client. The invocation uses the approved CLI options together, and captured
stdout must equal exactly the expected `id: title` lines in the expected
order. Name the decisive test
`apps/notes_cli/tests/test_cli_integration.py::test_list_query_uses_client_and_service`.

This one scenario traverses every production component together — CLI
argument handling → `list_command` → real `NotesClient` → real httpx
transport over real sockets → uvicorn → FastAPI routing → crud → SQLite —
which is what makes it the decisive check for R6 in
`tasks/20261102-notes-query-capability/000-main.md`.

The automated path invokes `main()` rather than the installed console-script
shim; packaging is not part of the requested service-query capability.

### Ordered steps

1. Restore the real module layout so `notes_cli.cli:main` is importable,
   declare the `notes-client` runtime dependency, and repair the missing
   import in `tests/test_cli.py` (baseline `NameError`); confirm the CLI
   suite is green again before continuing (L4).
2. Add the approved options to the `list` subparser and forward them in
   `list_command()`.
3. Extend the CLI unit tests for parsing, forwarding, and existing output
   behavior.
4. Add `uvicorn` to the CLI package's test/development dependencies and build
   the live-server fixture (loopback port, isolated subprocess working
   directory, `NOTES_API_URL` wiring, API-based seeding).
5. Add and run the combined end-to-end scenario (L3).
6. Update `apps/notes_cli/README.md` with the approved options and an
   example.
7. Run the CLI suite (unit + end-to-end); confirm clean collection and exit.

### Risks and the way back

- A live service test needs a server runner such as `uvicorn`; keep any added
  dependency limited to CLI development/testing. If the live scenario is
  blocked, report L3 as blocked rather than weakening it into a mock.
- Live-server flakiness (port binding, startup timing, lifespan): mitigate
  with a loopback port, readiness polling, and per-test temporary working
  directories; set `NOTES_API_URL` per test to avoid leakage.
- Relative SQLite path could collide with repo state: contained by the
  isolated working directory.
- Blast radius: one app package (module layout, CLI code, its tests, its
  README, its dependency list). Reverting this boundary restores the prior
  CLI; the service and client are untouched.

### Implementation decisions and open questions

- In-process `main()` invocation instead of a subprocess console-script call
  for the automated check — decided here: it traverses the CLI, reusable
  client, transport, and service without making the test depend on package
  installation.
- L4 is verified manually rather than by the automated suite: after
  installing both packages, run
  `NOTES_API_URL=http://127.0.0.1:<port> notes list` against a locally
  running service and confirm the expected `id: title` lines print. The
  automated end-to-end check keeps invoking `main()` in-process to avoid
  installation-dependent subprocess flakiness; the manual smoke command is
  what proves the installed entry point itself works.
- CLI option names remain open until the API contract is approved.

### Documentation

- `apps/notes_cli/README.md` — audience is CLI users; document the options
  with one example invocation including `NOTES_API_URL`. No new pages.

### Task checklist

- [ ] Add options and forwarding in the CLI.
- [ ] Update CLI unit tests for parsing, forwarding, and existing output.
- [ ] Add `uvicorn` dev/test dependency and the live-server fixture.
- [ ] Add and pass the combined end-to-end scenario (L3).
- [ ] Update package README with approved options and an example.
- [ ] Full CLI suite exits cleanly; record results in Implementation notes.

### Requirement verification

- L1 → CLI unit tests for parsing and forwarding.
- L2, L3 → the single live end-to-end scenario described above; it is the
  decisive evidence for R6 in
  `tasks/20261102-notes-query-capability/000-main.md` and is not waivable or
  mockable. Evidence: the CLI suite run with clean collection and exit,
  including that scenario.
- L4 → the named manual smoke command in "Implementation decisions and open
  questions" run against a locally running service, plus the declared
  `notes-client` dependency. Not covered by automation: the installed
  console-script shim is exercised only by that manual command.
