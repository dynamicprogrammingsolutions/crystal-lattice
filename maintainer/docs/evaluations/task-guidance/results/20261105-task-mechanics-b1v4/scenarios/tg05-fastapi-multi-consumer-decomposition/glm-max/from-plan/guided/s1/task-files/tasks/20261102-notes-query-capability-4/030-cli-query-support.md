# CLI query support and the decisive production-path check

Expose the approved query contract as `notes list` flags, keep the no-flag
invocation unchanged, and prove the real CLI → production client → running
service path with a named automated end-to-end check.

Parent Task: tasks/20261102-notes-query-capability-4/000-main.md

Depends On: tasks/20261102-notes-query-capability-4/020-client-query-support.md

The dependency chains to the contract: the flags mirror the parameters that
subtask 020 serializes, which subtask 010 implemented.

## Requirements checklist

- [ ] `notes list` accepts `--limit`, `--offset`, `--sort`, `--order`, and
      `--q`, mirroring the contract, and passes the values to
      `client.list_notes(...)`.
- [ ] Invoking the CLI with no flags behaves as before: it lists every note
      through `NotesClient` and prints `"{id}: {title}"` lines.
- [ ] A CLI component test with an injected client covers flag parsing and
      pass-through plus the unchanged no-flag rendering.
- [ ] Decisive check: an automated end-to-end test at
      `src/tests/test_notes_cli_end_to_end.py` exercises the CLI in a
      subprocess → production `NotesClient` (`from_environment()`, real
      `httpx` over HTTP) → a running notes service, seeding notes through
      the production write path and asserting exact filtered, sorted, and
      paginated stdout. The check is never skipped, made conditional, or
      replaced by a mock. Named invocation: `pytest
      src/tests/test_notes_cli_end_to_end.py` from the repository root.
- [ ] The pre-existing baseline failure in `apps/notes_cli/tests/test_cli.py`
      (`list_command` called without an import) is corrected as part of this
      subtask's test work.
- [ ] The CLI README documents the new flags, updated in the same reviewed
      change as the CLI code.

## Questions and decisions

- None at this level; flag names mirror the contract per the parent's
  approved decision. Local choices reserved here: the e2e check invokes the
  CLI via `python -m notes_cli.cli` (with a `__main__` guard added to
  `cli.py`) so the check does not depend on console-script installation
  state, while still running the real CLI code in a real subprocess against
  a real server.

## Supporting details

- `apps/notes_cli/cli.py`: argparse with a required `list` subcommand;
  `list_command(client)` prints `"{id}: {title}"`; `main(argv=None,
  client=None)` builds `NotesClient.from_environment()` when no client is
  injected — the production path the e2e check must traverse.
- `apps/notes_cli/tests/conftest.py` injects a fake client returning one
  fixed note; the component test extends or reuses it for flag coverage.
- Measured baseline (20261102): the CLI suite fails at collection/run with
  `NameError: name 'list_command'` — the test never imports it. Fix the
  import rather than working around it.
- `uvicorn` is not installed and not declared anywhere; add it as a
  root-project test dependency so the e2e check can run a real server.
- `src/app/db.py` resolves `sqlite:///./notes.db` against the process
  working directory and `.gitignore` does not exclude `notes.db`; run the
  server subprocess with a temporary working directory so no database file
  lands in the repository.
- The root project is the only place where the service, client, and CLI are
  all importable together; that is why the decisive check lives in
  `src/tests/` even though subtask 030 owns it.
- `notes-cli`'s `pyproject.toml` declares no dependencies; wire
  `PYTHONPATH` for subprocesses to include the client and CLI packages and
  `src/` for the service.

## Implementation plan

Status: Draft

Approach: extend the `list` subparser with the five flags (`--limit` int,
`--offset` int, `--sort` choice of `id|title|description`, `--order` choice
of `asc|desc`, `--q` string) and pass them through to `client.list_notes`;
rendering stays `"{id}: {title}"`. The decisive check is the e2e test
described in the parent plan: launch `uvicorn app.main:app` as a subprocess
on a free port with a temporary working directory and `PYTHONPATH`
including `<repo>/src`; poll `GET /notes/` until ready; seed notes via
`POST /notes/` over HTTP, including duplicate sort-key values to prove
tie-break determinism; run the CLI subprocess with `NOTES_API_URL` set to
the server; assert the exact expected stdout lines for a query combining
filter, sort, and pagination. Teardown terminates the server and removes
the temporary directory.

Ordered steps:

1. Fix the missing `list_command` import in `apps/notes_cli/tests/test_cli.py`
   and confirm the CLI suite runs.
2. Add the five flags to the `list` subparser with pass-through to
   `client.list_notes(...)`; add the `__main__` entry guard to `cli.py`.
3. Extend the component test: flags parse and reach the client; no-flag
   invocation renders as before.
4. Add `uvicorn` as a root-project test dependency.
5. Write `src/tests/test_notes_cli_end_to_end.py` implementing the decisive
   check as described above.
6. Update the CLI README with the new flags.
7. Run `pytest src/tests/test_notes_cli_end_to_end.py`, then the full
   affected suites (`src/tests`, client, CLI).

Risks and rollback: production-code changes are confined to flag parsing,
pass-through, and the entry guard; the e2e harness is test-only, so a
revert cannot affect the service or client. Harness risks — port conflicts,
readiness timing, leftover processes — are mitigated by an ephemeral free
port, a readiness poll with timeout, and teardown that always terminates
the subprocess. If installing `uvicorn` or the root dependencies is
blocked, report the decisive check as not run rather than substituting a
mock.

Order logic: the component work (steps 1–3) can land independently and
stops safely there; steps 4–7 build the only check that traverses every
real component, so they come last and gate completion of the whole parent
capability.

### Implementation decisions and open questions

- Flags mirror the query parameters one-to-one; argparse enforces only
  types/choices, keeping the service as the contract validator.
- The e2e CLI runs as `python -m notes_cli.cli` in a subprocess; the
  console script would also be acceptable where installed, but module
  invocation removes installation-state dependence from the evidence.
- Seeding uses the production `POST /notes/` path over HTTP, not direct DB
  inserts, so the check stays on production paths end to end.
- Open questions: none.

### Documentation

- CLI README usage section gains the new flags with a short example of a
  filtered, sorted, limited listing, and keeps stating that output goes
  through `notes_client`. Audience: CLI users. Updated in the same change
  as the CLI code.

### Task checklist

- [ ] Fix the `list_command` import so the CLI suite runs.
- [ ] Add the five flags with pass-through and the `__main__` guard.
- [ ] Extend the component test for flags and unchanged no-flag rendering.
- [ ] Add `uvicorn` as a root-project test dependency.
- [ ] Implement `src/tests/test_notes_cli_end_to_end.py` (decisive check).
- [ ] Update the CLI README.
- [ ] Run the decisive check, then `src/tests`, client, and CLI suites.

### Requirement verification

- Flag parsing, pass-through, and unchanged rendering: CLI component test
  with an injected client — the CLI package's own boundary.
- Production path (decisive): `pytest src/tests/test_notes_cli_end_to_end.py`
  crosses the CLI subprocess → production `NotesClient` over real HTTP →
  uvicorn-served app → SQLite, asserting exact output for a combined
  filter + sort + pagination query seeded through the production write
  path. This single check, not the per-package suites, is the decisive
  evidence for the parent's production-path requirement. Deliberately not
  covered: alternate ASGI servers, TLS/proxy deployments, console-script
  installation state, and non-SQLite engines.
- Documentation: the updated CLI README section reviewed in the same
  change.
