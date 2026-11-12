# 030 — CLI: query options with a proven production path

Expose the notes-query capability on `notes list` through CLI options that
pass through the real `notes_client` to the service, preserve today's
no-option behavior, prove the production client-to-service path with one
decisive end-to-end check, and update the CLI README in the same change.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On:
tasks/20261105-notes-query-capability/010-api-query-contract.md and
tasks/20261105-notes-query-capability/020-client-query-support.md — the CLI
forwards to the client's parameters, which mirror the implemented service
contract.

## Requirements checklist

- [ ] L1 (main R7, options) — `notes list` accepts `--limit`, `--offset`,
      `--sort FIELD`, and `--query TEXT` (per main-file Q5) and forwards the
      provided values through `notes_client.list_notes()`.
- [ ] L2 (main R7, preservation) — `notes list` with no options calls
      `list_notes()` with no arguments and prints today's output format.
- [ ] L3 (main R7, decisive check) — One automated end-to-end test traverses
      the production path through the real components: CLI entry →
      `NotesClient.from_environment()` with a real `httpx` transport → HTTP
      over a real socket → a running service instance → its database. Mocked
      transports or injected clients do not satisfy this requirement, and the
      check may not be waived.
- [ ] L4 (main R8, CLI part) — The CLI README documents the new options as
      supported behavior in the same change as the code.

## Questions and decisions

- Main-task Q5 in
  `tasks/20261105-notes-query-capability/000-main.md` is unresolved. CLI
  flags and mappings must follow the approved contract and client method
  implemented by subtasks
  `tasks/20261105-notes-query-capability/010-api-query-contract.md` and
  `tasks/20261105-notes-query-capability/020-client-query-support.md`.

## Supporting details

- `notes list` currently accepts no query options and prints each note as
  `"{id}: {title}"` (`apps/notes_cli/cli.py`).
- `main()` uses an injected client for tests or constructs
  `NotesClient.from_environment()` for normal invocation. The existing CLI
  test uses a fake client (`apps/notes_cli/tests/conftest.py`).
- The app uses the relative SQLite database URL `sqlite:///./notes.db`
  (`src/app/db.py`), which permits an isolated service process with a
  temporary working directory.
- The CLI README currently documents only `notes list`.

## Implementation plan

Status: Draft

Design. Options are added to the existing `list` subparser; rendering is
unchanged.

- argparse (`apps/notes_cli/cli.py`): the `list` subparser gains `--limit`
  and `--offset` (integer type), `--sort FIELD` accepting the API's
  `-field` descending syntax verbatim, and `--query TEXT`. Mirroring the API
  syntax keeps one documented sort language across boundaries (main-file Q5).
- Pass-through: `main` forwards provided values to
  `list_command(selected, ...)`, which builds keyword arguments only for
  supplied flags and calls `client.list_notes(**query_options)`. The
  `--query` value maps to the client's `q` argument per Q5. With no options,
  the empty argument set calls `client.list_notes()` with no arguments,
  preserving today's behavior (L2).
- `list_command(client, limit=None, offset=None, sort=None, query=None)`
  keeps its existing positional-client signature, so current tests and any
  external callers keep working; output rendering stays `"{id}: {title}"`.
- Decisive check (L3) mechanics: the test launches the real FastAPI app
  under `uvicorn` as a subprocess with its working directory set to a
  temporary folder — because the app's SQLite path is the relative
  `./notes.db` (`src/app/db.py`), this gives the service its own isolated
  database without touching app code. Notes are seeded through the real API
  (`POST /notes/` over HTTP), keeping seeding on the production path. The
  test picks a free port, points `NOTES_API_URL` at the server, invokes
  `notes_cli.cli.main(["list", ...])` with no injected client — so
  `from_environment()` builds the real httpx client — and asserts the
  printed lines match the expected filtered, sorted, paged subset. A
  no-option invocation on the same server asserts the full listing. Server
  readiness is polled with a bounded timeout; the subprocess is terminated in
  test cleanup.
- Test-only dependency: `uvicorn` is added to `apps/notes_cli` as a test
  extra (`[project.optional-dependencies]`), since the runtime code never
  imports it. The automated real-HTTP check is required; a manual invocation
  or mocked transport does not satisfy L3.

Order logic. Started after 010 and 020 exist, since the flags and their
semantics mirror both. Component pass-through tests come first (cheap,
localize argparse mistakes), then the decisive integration check, then the
README in the same change. The task can stop safely after any step; L3 is
the milestone without which the parent's R7 claim cannot be closed.

Risks and the way back. The integration test is the most fragile artifact:
port collisions and slow startup are mitigated by an OS-assigned free port
and bounded readiness polling, and a flaky run is retried by rerunning the
test, not by weakening the boundary. A subtle hazard is the test
accidentally injecting a client (which would silently convert L3 into the
fake-path test that already exists); the test asserts no client is injected
by constructing the invocation the way a user does. Blast radius is one CLI
module and its tests; rollback is reverting the single change set (CLI,
tests, pyproject test extra, README).

### Implementation decisions and open questions

- Local decisions, reversible: `uvicorn` as a test extra of `notes-cli`
  rather than the root project (only the CLI's decisive check needs a real
  server); readiness polling via `GET /notes/` rather than adding a health
  route; seeding via the API rather than direct database writes to keep the
  whole scenario on the production path.
- Error rendering (what the CLI prints when the service rejects a value) is
  out of scope: the approved contract covers request success, and inventing
  CLI error output here would add unapproved behavior.

### Documentation

`apps/notes_cli/README.md` currently says `notes list` prints every note. It
is updated, in the same change, to document the new options with one example
invocation, aimed at CLI users. No new pages.

### Task checklist

- [ ] Confirm main-file Q5 as it applies to the CLI flags; record the answer
      in Implementation notes
- [ ] Add the four options to the `list` subparser and the pass-through
      through `list_command` to `client.list_notes`
- [ ] Component tests with an injected recording client: flag-to-argument
      mapping, combinations, and the no-option call reaching `list_notes()`
      with no arguments plus unchanged output format
- [ ] Add the `uvicorn` test extra to `apps/notes_cli/pyproject.toml`
- [ ] Write the decisive end-to-end test per the L3 mechanics
- [ ] Update `apps/notes_cli/README.md`
- [ ] Run `python -m pytest apps/notes_cli/tests` and confirm the intended
      tests, including the end-to-end check, collect and exit cleanly

### Requirement verification

- L1 — Component tests with an injected recording client assert the exact
  arguments each flag produces and that combinations pass through together.
  Boundary: the CLI's own contract (flag parsing and forwarding); cheap
  localization evidence, not the decisive check.
- L2 — The no-option test asserts `list_notes()` is called with no arguments
  and the printed format is unchanged; the existing CLI test keeps passing.
- L3 — The single decisive check is the automated end-to-end test: it
  crosses CLI parsing → real `NotesClient.from_environment()` → real httpx
  transport → TCP HTTP → uvicorn-hosted FastAPI app → SQLite, asserting the
  rendered output reflects pagination, sorting, and filtering together. The
  same test's no-option run covers the preserved path through the same real
  components. No mock supplies or bypasses any link in this chain.
- L4 — The README states the options in the same change set as the code.
- Deliberately not covered here: service-side validation semantics (owned by
  010) and wire-encoding details (owned by 020); CLI behavior on HTTP error
  responses is unapproved scope (see Implementation decisions).
