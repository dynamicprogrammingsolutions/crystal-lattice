# CLI: `notes list` query options and production-path proof

Owns the CLI half of the notes-query capability: mirror the contract as `notes list` options, forward them through the reusable client, and prove the production client-to-service path end to end with the named decisive check.

Parent Task: tasks/20261029-notes-query-capability/000-main.md

Depends On: tasks/20261029-notes-query-capability/010-api-query-contract.md, tasks/20261029-notes-query-capability/020-client-query-parameters.md.

## Requirements checklist

- [ ] L1. `notes list` accepts options mirroring the approved contract (subtask 010) and forwards them through `NotesClient.list_notes()`.
- [ ] L2. A no-option `notes list` keeps current behavior: same `"{id}: {title}"` output for the same data, produced via the client's unchanged default call.
- [ ] L3. `apps/notes_cli/README.md` documents the new options in the same change as the code.
- [ ] L4. Decisive check (named): an automated end-to-end run of the real CLI as a subprocess — with no injected client, so `main()` constructs `NotesClient.from_environment()` itself — against a real uvicorn-served service, asserting filtered/ordered/windowed output and run-to-run stability. Exact invocation: from an ephemeral venv with `notes-client` and `notes-cli` installed (editable) and the service runnable via `PYTHONPATH=src`:

  1. `uvicorn app.main:app --port <free-port>` (repo root, `PYTHONPATH=src`)
  2. Seed notes via `POST /notes/` on that port
  3. `NOTES_API_URL=http://127.0.0.1:<free-port> notes list --limit 2 --offset 1 --sort -title --q note`
  4. Assert stdout lines match the expected `id: title` sequence computed from the seeded data; repeat step 3 and assert identical output (stability); also run `NOTES_API_URL=... notes list` with no options and assert it matches the pre-change listing.

## Supporting details

- `apps/notes_cli/cli.py`: `main(argv=None, client=None)` builds the parser (`list` subcommand), then calls `list_command(selected)`; `client=None` selects `NotesClient.from_environment()` — that is the production path L4 must traverse.
- `apps/notes_cli` declares no dependencies and is not installed by default; console script `notes = notes_cli.cli:main` comes from its `pyproject.toml`. If editable installation fails, the documented fallback is `PYTHONPATH=src:packages/notes_client:apps/notes_cli python -c "from notes_cli.cli import main; main(['list','--limit','2','--offset','1','--sort','-title','--q','note'])"` — record any fallback use as a deviation in Implementation Notes.
- `apps/notes_cli/tests/test_cli.py` calls `list_command` without importing it; the suite's current state must be confirmed first and the missing import repaired (in-scope harness fix, parent decision 4).
- Existing CLI tests use a fake client (`tests/conftest.py`) — acceptable as supporting evidence for argument parsing and output formatting only; they must not stand in for L4.
- Suite runs with `PYTHONPATH=apps/notes_cli`; no pytest config exists.

## Execution plan

Status: Draft

First confirm/repair the existing CLI suite so there is a green baseline. Add the four options to the `list` subparser (`--limit`, `--offset`, `--sort`, `--q`) with defaults of `None` so unset options are simply not forwarded, and pass them through `list_command` → `client.list_notes(...)`. Unit tests with the existing fake-client fixture (extended to record arguments) cover option parsing and forwarding; output formatting tests cover L2. Then implement the L4 harness (ephemeral venv, editable installs, uvicorn fixture on a free port, API-seeded data, subprocess invocation exactly as named) and the assertions for filtering, ordering, windowing, stability, and the no-option regression. Update the CLI README.

### Implementation decisions and open questions

- CLI options mirror the HTTP contract names (`--limit`, `--offset`, `--sort`, `--q`) so users transfer knowledge 1:1 across boundaries; output format is unchanged (`{id}: {title}` lines). Any error surfaced by the service (e.g., 422) is allowed to fail the command loudly; no new CLI-side error behavior is invented for unspecified inputs.
- L4 is owned here and may not be waived or substituted with the in-process fake-client tests; if the automated check cannot be made to traverse the real path, record the blocked evidence rather than downgrading the check.

### Documentation

- `apps/notes_cli/README.md`: document the new options with a short example invocation, keeping the existing "prints through `notes_client`" framing.

### Task checklist

- [ ] Confirm/repair existing CLI suite baseline (missing import)
- [ ] Add options to `list` subparser and forward through `list_command`
- [ ] Supporting unit tests (parsing, forwarding, formatting, no-option regression)
- [ ] L4 end-to-end harness + assertions as named in the decisive check
- [ ] Update `apps/notes_cli/README.md`
- [ ] Run the CLI suite (`PYTHONPATH=apps/notes_cli python -m pytest apps/notes_cli/tests`) and confirm clean pass

### Requirement verification

- L1/L2 → unit tests with the recording fake client (supporting) plus the no-option assertion inside L4 (decisive).
- L4 → the named subprocess run against the real server; it traverses CLI → `from_environment()` → real HTTP → real app → SQLite in one check, which is the requirement's production-path proof.
- L3 → README diff in the same change set, checked against implemented behavior.

### Additional implementation verification

- After 010–030, run all three suites back to back from a controlled working directory (see parent's cross-boundary checklist) and confirm each collects and exits cleanly.
