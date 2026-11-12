# 030 — CLI: `notes list` query options with end-to-end proof

Add the query options to the `notes list` command and prove the production
client-to-service path with one automated end-to-end check.

Parent Task: tasks/20261102-notes-query-capability/000-main.md

Depends On:
tasks/20261102-notes-query-capability/010-api-query-contract.md and
tasks/20261102-notes-query-capability/020-client-query-parameters.md (the
CLI forwards to the client method added in 020 against the contract frozen
in 010).

## Requirements checklist

- [ ] L1. `notes list` accepts `--limit`, `--offset`, `--sort`, and `--query`
      options mirroring the decided contract and forwards them through
      `NotesClient.list_notes()`.
- [ ] L2. The end-to-end check uses the production path only: the CLI code
      path with `NotesClient.from_environment()` (real `httpx` client), a
      real HTTP server, and the real service. No query-capability test
      double participates in it.
- [ ] L3. One automated scenario exercises pagination, sorting, and filtering
      together (parent R6): a live FastAPI service on `127.0.0.1` at an
      ephemeral port, seeded through the public API, invoked CLI options,
      and stdout asserted to contain exactly the expected page in the
      expected order.
- [ ] L4. `apps/notes_cli/README.md` documents the options and an example run
      against `NOTES_API_URL` in the same change as the code; the package
      version is bumped.
- [ ] L5. Existing CLI unit tests (parsing and printing, stub-client style)
      are updated for the new options and stay green.

## Supporting details

- CLI today: `list_command(client)` prints `{id}: {title}` per note;
  `main()` builds an argparse parser with a bare `list` subcommand and
  selects `NotesClient.from_environment()` unless a client is injected
  (`apps/notes_cli/cli.py:6-17`). `NOTES_API_URL` selects the service.
- Existing CLI tests inject a stub client
  (`apps/notes_cli/tests/conftest.py`); they can verify parsing and printing
  but cannot prove the production path — that is exactly why L3 exists and
  why it may not be replaced by a mock.
- `uvicorn` is not currently a dependency anywhere; the live server needs it
  as a new dev/test dependency of `apps/notes_cli`.
- The service app (`app.main:app`) connects to `sqlite:///./notes.db` and
  creates tables at import time relative to the process working directory —
  the live-server fixture must isolate the working directory per test so
  repo state and other tests are untouched.
- Seeding through the public API (`POST /notes/` via the real client/HTTP)
  keeps the scenario product-real; no test-only data shortcuts.

## Implementation plan

Status: Draft

### Design

`main()` gains the four options on the `list` subcommand; `list_command()`
forwards them to `client.list_notes(...)`. The CLI validates only argument
syntax (argparse); semantic validation stays with the service — the CLI is
thin at its edge. No new error handling is added (parent Q5): behavior when
the service rejects a request is unchanged.

The end-to-end fixture starts a real `uvicorn.Server` for `app.main:app` on
`127.0.0.1` port 0 in a background thread, waits for `server.started`, and
derives the bound URL from the bound socket. The fixture runs the server
with its working directory in a per-test temporary path and points
`NOTES_API_URL` at the bound URL. Seed notes with distinct titles are
created through `NotesClient`/HTTP, then `main([...])` is invoked in-process
with combined options (`--limit`, `--offset`, `--sort`, `--query`), and
captured stdout must equal exactly the expected `id: title` lines in the
expected order.

This one scenario traverses every production component together — CLI
argument handling → `list_command` → real `NotesClient` → real httpx
transport over real sockets → uvicorn → FastAPI routing → crud → SQLite —
which is what makes it the decisive check for parent R6.

Deliberate exclusions: the setuptools console-script shim is packaging, not
product logic, and is covered by the manual invocation below rather than by
automation.

### Ordered steps

1. Add the four options to the `list` subparser and forward them in
   `list_command()`.
2. Extend the stub-client unit tests for parsing and printing of the new
   options (L5).
3. Add `uvicorn` as a dev/test dependency of `apps/notes_cli`; build the
   live-server fixture (ephemeral port, isolated working directory,
   `NOTES_API_URL` wiring, API-based seeding).
4. Add the combined end-to-end scenario (L3) and run it.
5. Update `apps/notes_cli/README.md` (L4) and bump the package version.
6. Run the CLI suite (unit + end-to-end); confirm clean collection and exit.

### Risks and the way back

- New `uvicorn` dependency: dev/test-only for this app; if adding it is
  blocked, the live scenario cannot run and L3 must be reported as blocked
  evidence rather than weakened into a mock.
- Live-server flakiness (port binding, startup timing, lifespan): mitigated
  by ephemeral port, waiting on `server.started`, and per-test temporary
  working directories; `NOTES_API_URL` is set per test to avoid leakage.
- Relative SQLite path could collide with repo state: contained by the
  isolated working directory.
- Blast radius: one app package (CLI code, its tests, its README). Rollback
  is reverting this package's commit; the service and client are untouched.

### Implementation decisions and open questions

- Option names `--limit`, `--offset`, `--sort`, `--query` (parent D2) —
  decided here; `--query` avoids overloading the shell-common `-q` and reads
  naturally for a filter.
- In-process `main()` invocation instead of a subprocess console-script call
  for the automated check — decided here: it traverses all product
  components while avoiding installation-dependent subprocess flakiness;
  the console-script path gets a manual verification instead.
- Open: none at this boundary beyond the parent's Q1–Q5.

### Documentation

- `apps/notes_cli/README.md` — audience is CLI users; document the options
  with one example invocation including `NOTES_API_URL`. No new pages.

### Task checklist

- [ ] Add options and forwarding in the CLI.
- [ ] Update stub-client unit tests for the new options (L5).
- [ ] Add `uvicorn` dev/test dependency and the live-server fixture.
- [ ] Add and pass the combined end-to-end scenario (L3).
- [ ] Update package README and bump version (L4).
- [ ] Full CLI suite exits cleanly; record results in Implementation notes.

### Requirement verification

- L1, L5 → updated stub-client unit tests (parsing/printing boundary).
- L2, L3 → the single live end-to-end scenario described above; it is the
  decisive evidence for parent R6 and is not waivable or mockable. Evidence:
  the CLI suite run with clean collection and exit, including that scenario.
- L4 → README diff plus version bump in the same change.
- Not covered by automation: the installed `notes` console script itself —
  covered by the manual invocation below.

### Additional implementation verification

- Manual check (recommended at completion): start the service locally, then
  run `NOTES_API_URL=http://127.0.0.1:8000 notes list --limit 5 --sort
  -title --query alpha` and confirm paged, filtered, descending output. This
  exercises the installed entry point that automation deliberately skips.
