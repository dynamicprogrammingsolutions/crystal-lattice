# 030 — CLI: query flags and production-path proof

Expose the notes-query capability as `notes list` flags and prove the
production client-to-service path with an end-to-end test against a real
running service through the production `NotesClient`. This subtask owns the
parent task's decisive check for the whole capability.

Parent Task: tasks/20261102-notes-query-capability/000-main.md
Depends On: tasks/20261102-notes-query-capability/020-client-query-support.md

## Requirements checklist

- [ ] `notes list` accepts `--limit N`, `--offset N`,
      `--sort {id,title,description}`, `--order {asc,desc}`, and
      `--search TEXT`, mapping to the client arguments (`--search` → `q`);
      defaults match the API defaults.
- [ ] Calling `notes list` without flags produces today's output unchanged
      (`id: title` per note).
- [ ] Contract-invalid flag values (limit outside 1–100, negative offset,
      invalid sort/order choices) fail locally with a clear message and
      nonzero exit before any request is sent.
- [ ] A filtered, sorted, and paginated query run through the CLI returns the
      expected notes from a real running service reached via the production
      `httpx` transport and `NotesClient.from_environment()` — the parent
      task's decisive end-to-end check.
- [ ] `apps/notes_cli/README.md` documents the flags with an example, in the
      same change.

## Questions and decisions

None open. Dependency: work starts only after 020 completes, so the CLI calls
a client that already supports the arguments.

## Supporting details

- Current CLI: `main(argv=None, client=None)` builds an argparse parser with a
  single `list` subcommand; `list_command(client)` prints
  `f"{note['id']}: {note['title']}"`. The `client` parameter stays the
  injection seam for unit tests; the end-to-end test must not use it.
- The CLI test fixture (`apps/notes_cli/tests/conftest.py`) provides a fake
  client whose `list_notes()` takes no arguments; flag tests need a fake
  accepting the new keyword arguments.
- Environment: no committed venv or lockfile, and the system Python lacks the
  runtime dependencies. The end-to-end environment needs a venv with the root
  project's dependencies plus `uvicorn` and editable installs of
  `packages/notes_client` and `apps/notes_cli` (`notes-cli` declares no
  dependencies, so `notes-client` must be installed explicitly).
- Service startup: `app.main:app` connects SQLite from the lifespan;
  `app/db.py` opens `./notes.db` relative to the working directory, so
  launching the server with a temporary working directory isolates its
  database.
- The production transport is the `httpx.Client` built by
  `NotesClient.from_environment()` from `NOTES_API_URL`.

## Implementation plan

Status: Draft

Design: add the five options to the existing `list` subparser (`type=int` for
`--limit`/`--offset`, `choices=` for `--sort`/`--order`, plain text for
`--search`); validate the documented bounds locally (limit 1–100, offset >= 0)
so invalid input exits nonzero via `parser.error` before any request; pass the
provided values through to `client.list_notes(...)`, omitting unset ones so
the flag-less request is identical to today. Output formatting is unchanged.

End-to-end check (the decisive one): a pytest integration test that (1)
prepares the runtime described in Supporting details; (2) launches
`uvicorn app.main:app` as a subprocess with a temporary working directory and
a free port, polling `/notes/` until ready; (3) seeds notes by POSTing over
HTTP; (4) runs the real `notes` console script as a subprocess with
`NOTES_API_URL` pointed at the server — or
`python -c "from notes_cli.cli import main; main([...])"` if the entry point
is not installed — and asserts the printed lines match the expected
filtered/sorted/paged result; (5) also runs the flag-less command and asserts
it prints every seeded note; (6) terminates the server and removes the
temporary directory. The console-script form is preferred because it also
proves the installed entry point; both forms cross the real CLI → client →
HTTP → service path.

Order of work: fake-client flag tests, then flag implementation and local
validation, then the README, then the end-to-end test and environment setup.

Risks: duplicated bounds between CLI and API can drift — the end-to-end test
pins the exercised combination and the READMEs state the single contract; a
server subprocess can hang or leak — readiness polling with a timeout and
guaranteed teardown keep it contained. Rollback: revert the parser options and
the new test; the end-to-end test is additive infrastructure.

### Implementation decisions and open questions

- Flag naming: `--search` maps to the API's `q` (a literal `--q` reads
  poorly); the other flags mirror their parameter names. This is an
  application-level naming choice recorded here; change it before execution if
  a different name is preferred.
- Local bounds validation mirrors the documented contract for a clean nonzero
  exit; the service remains authoritative for the wire contract.
- The end-to-end test runs the CLI as a subprocess against a real uvicorn
  server with an isolated temporary SQLite file; it uses neither the
  `client=` injection seam nor any test fake on that path.
- Open question: none.

### Documentation

Update `apps/notes_cli/README.md`: list the new flags with one realistic
example (e.g. `notes list --search note --sort title --limit 5`), state that
the flags map to the service query parameters, and keep the existing
"prints every note" statement true for the flag-less form.

### Task checklist

- [ ] Extend the CLI test fake to accept `list_notes(**kwargs)`; add
      flag-parsing/formatting tests, including unchanged flag-less output and
      locally rejected invalid values with nonzero exit.
- [ ] Implement the parser options, local bounds validation, and pass-through
      to `list_notes` in `apps/notes_cli/cli.py`.
- [ ] Prepare the end-to-end runtime (venv with root dependencies, `uvicorn`,
      and editable installs of `notes-client` and `notes-cli`), recording
      `uvicorn` in the root `pyproject.toml`.
- [ ] Add the end-to-end test described above.
- [ ] Update `apps/notes_cli/README.md`.
- [ ] Run the full CLI suite including the end-to-end test
      (`PYTHONPATH=apps/notes_cli:packages/notes_client python -m pytest
      apps/notes_cli/tests`) and record results.

### Requirement verification

- Decisive parent check: the end-to-end test — real `notes` process,
  production `NotesClient`/`httpx` transport, real HTTP to a real uvicorn
  server over SQLite. CLI, client, and service are exercised together; no
  mock supplies or bypasses any layer on this path.
- Flag parsing and local validation: unit tests with the fake client; these
  deliberately do not prove the service path (the end-to-end test does).
- Documentation: the README example is the command shape the end-to-end run
  uses.
- Not covered: Windows console behavior, packaged (non-editable)
  distribution installs, and concurrent CLI invocations.
