# CLI query support and production-path proof (notes CLI)

Expose the approved query contract as `notes list` options through the
production client, preserve bare `notes list` behavior, and prove the real
CLI → `notes_client` → running-service path with a decisive check.

Parent Task: tasks/20261029-notes-query-capability-3/000-main.md

Depends On:
- tasks/20261029-notes-query-capability-3/010-api-query-contract.md
- tasks/20261029-notes-query-capability-3/020-client-query-support.md
  (CLI options must flow through the new client arguments; the production
  path needs both the API capability and the client forwarding).

## Requirements checklist

- [ ] `notes list` supports the query capability through options mirroring
      the approved contract (adapted to CLI conventions).
- [ ] Bare `notes list` preserves current behavior: every note printed as
      `id: title` lines through `notes_client`.
- [ ] Component tests prove option parsing and the option-to-client-argument
      mapping (injected fake client is acceptable for parsing only).
- [ ] **Decisive production-path check:** one check that traverses the real
      CLI, the real environment-based client, real HTTP, and the real running
      service in a single run — no injected client, no mocked transport. It
      may not be waived or replaced by the mocked CLI tests.
- [ ] `apps/notes_cli/README.md` documents the new options and the unchanged
      bare-command behavior in the same reviewed change.

## Supporting details

- Console script: `notes = notes_cli.cli:main`
  (`apps/notes_cli/pyproject.toml`). `main(argv=None, client=None)` falls
  back to `NotesClient.from_environment()` reading `NOTES_API_URL` (default
  `http://127.0.0.1:8000`) — this fallback is the production path to prove.
- Existing harness: `apps/notes_cli/tests/conftest.py` injects a fake
  `Client` returning one note; current tests never cross the client/service
  boundary. Keep them for option-mapping evidence only.
- Named decisive check (exact invocation):
  1. Start the real service: `uvicorn app.main:app --port 8000` (from the
     repository root; real `notes.db`).
  2. Seed via the public API, e.g.
     `curl -s -X POST http://127.0.0.1:8000/notes/ -H 'content-type: application/json' -d '{"title": "...", "description": "..."}'`
     with notes crafted to expose ordering, filtering, and page size.
  3. Run the installed console script through the production client:
     `NOTES_API_URL=http://127.0.0.1:8000 notes list --limit 1` and e.g.
     `NOTES_API_URL=http://127.0.0.1:8000 notes list --sort <field> --filter <term>`.
  4. Assert the printed `id: title` lines match the expected query results
     (count, order, matches), and that a bare
     `NOTES_API_URL=http://127.0.0.1:8000 notes list` still prints all notes.
- Workspace safety: `src/app/db.py` hardcodes `sqlite:///./notes.db`; run the
  check against a disposable copy of the workspace or remove the created
  `notes.db` afterward so no incidental files remain.
- If the console script is not installed in the execution environment, invoke
  the entry point via `python -m`-equivalent plumbing only if it reaches
  `NotesClient.from_environment()` unchanged; do not inject a client.

## Tasks

- [ ] Add `notes list` options for the approved contract (argparse).
- [ ] Map options onto the `NotesClient.list_notes()` arguments.
- [ ] Update/extend component tests for option parsing and mapping; keep bare
      `notes list` behavior covered.
- [ ] Perform the decisive production-path check above; capture the exact
      commands and observed output as evidence.
- [ ] Update `apps/notes_cli/README.md` in the same change.
- [ ] Run `apps/notes_cli/tests` plus the service and client suites; record
      results and mark requirements complete only with passing evidence.
