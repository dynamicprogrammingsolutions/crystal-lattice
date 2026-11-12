# CLI: notes query options and production-path proof

Expose the supported query options on `notes list` and prove the capability
through the production path: a real CLI invocation through the real
`NotesClient` HTTP transport against a real running notes service. The CLI
consumes the client package; it does not talk to the API directly.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/020-client-query-parameters.md

## Requirements checklist

- [ ] R6 — `notes list` exposes options for the approved query contract;
      output formatting (`{id}: {title}` lines) is unchanged.
- [ ] R6 (preservation) — The no-flag invocation produces the same output as
      today.
- [ ] R9 (CLI piece) — `apps/notes_cli/README.md` documents the supported
      flags and the unchanged no-flag behavior, in the same change as the
      code.
- [ ] R8 — Decisive production-path check: an automated end-to-end run that
      starts the real service (uvicorn subprocess, isolated working
      directory and sqlite DB), seeds notes through the public API, builds a
      real `NotesClient` over a real `httpx` transport pointed at the server,
      invokes the real CLI entry point, and asserts filtered, sorted,
      paginated, and no-flag output. No mocks or stubs participate in this
      check; it may not be waived or downgraded to an in-process transport.

## Supporting details

- `apps/notes_cli/cli.py`: `main(argv=None, client=None)` builds argparse
  with a required `list` subcommand; `list_command(client)` prints
  `f"{note['id']}: {note['title']}"` per note; production resolves the
  client via `NotesClient.from_environment()` (the `client=` parameter is a
  test seam only).
- Existing CLI tests inject a fake client with a zero-argument
  `list_notes()`; extending this shared harness to accept optional keyword
  arguments is updating maintained test infrastructure through a real
  consumer — keep the existing no-argument use working.
- No production-path check exists today (fact): no current CLI test crosses
  the real client and service. R8 builds the first one.
- `uvicorn` is not declared in any manifest (fact); it is required to run
  the real server for R8 and must be added as a test-only dependency
  (parent decision). If adding it is blocked, report the gap — do not
  substitute an in-process ASGI transport for the decisive check.
- `src/app/db.py` hardcodes `sqlite:///./notes.db` at import time (fact);
  the server subprocess must run with a temporary working directory so the
  end-to-end run cannot touch a developer's DB.
- The `notes-cli` package declares no dependencies; the harness relies on
  `notes_client` being importable, as the existing tests already do
  (assumption about the runtime environment, unchanged by this task).
- CLI flag syntax is a pending-confirmation decision in the parent's
  Questions and decisions; the proposed set is `--limit INT`, `--offset
  INT`, `--sort KEY`, `--descending` (boolean, avoiding a `-title` value
  that fights argparse's option prefix), and `--query TEXT` mapped to `q`.
  Confirm there before execution.

## Implementation plan

Status: Draft

Approach: the CLI stays a thin translation layer — parse flags, forward them
to `client.list_notes(...)`, keep rendering unchanged. Verification is
two-tier: cheap component tests for parsing/output through the existing
injected-client harness, and the single decisive end-to-end check that
traverses real CLI → real client → real service together.

1. Add the flags to the `list` subparser and forward parsed values to
   `client.list_notes(limit=..., offset=..., sort=..., q=...)`, mapping
   `--descending` to the descending sort form and `--query` to `q`; omit
   arguments the user did not supply so the no-flag call stays a bare
   `list_notes()`.
2. Component tests in `apps/notes_cli/tests/test_cli.py` via the injected
   client: flags translate to the correct client arguments, unsupplied flags
   are omitted, output lines and no-flag output are unchanged. Extend the
   conftest fake client to record keyword arguments while keeping its
   existing zero-argument behavior.
3. Build the end-to-end harness (R8): helper that (a) creates a temporary
   working directory, (b) starts the real app under `uvicorn` as a
   subprocess bound to an ephemeral localhost port, (c) waits for readiness,
   (d) seeds notes through the public API, then the test constructs
   `NotesClient(httpx.Client(base_url=...))` (or `from_environment` with
   `NOTES_API_URL` set) and invokes the real `main(argv)` — not
   `list_command` with an injected client — asserting stdout for a filtered
   query, a sorted+paginated query, and the no-flag baseline. Shut the
   server down and remove the temp directory afterwards.
4. Add `uvicorn` as a test-only dependency where the repo keeps test
   tooling (no existing dependency-group convention — confirm the location
   during execution, e.g. a root `dependency-groups` entry, and keep it out
   of the shipped packages' runtime dependencies).
5. Update `apps/notes_cli/README.md` with the flags and unchanged no-flag
   behavior.
6. Run the CLI suite, then the combined verification from the parent plan
   (all three packages' suites, plus the no-flag end-to-end baseline).

### Implementation decisions and open questions

Flag names are a pending-confirmation decision in the parent's Questions
and decisions (proposed set in Supporting details); confirm there before
execution. One execution-time choice is delegated: where the test-only
`uvicorn` dependency is declared, since the repo has no existing convention
— confirm the closest existing practice and report the choice.

### Documentation

`apps/notes_cli/README.md` updated in the same change; no new pages.

### Task checklist

- [ ] Flags added and forwarded; no-flag call unchanged (step 1)
- [ ] Component tests for translation and output (step 2)
- [ ] End-to-end harness and decisive R8 run over real components (steps 3)
- [ ] Test-only `uvicorn` dependency declared (step 4)
- [ ] CLI README updated (step 5)
- [ ] CLI suite green; combined three-suite verification run (step 6)

### Requirement verification

R8 maps to the step-3 end-to-end run — the only evidence that traverses the
real CLI, real `NotesClient` HTTP transport, and real running service
together; this is the parent plan's named decisive check for the whole
product connection and may not be replaced by the step-2 component tests.
R6 maps to the step-2 component tests (flag translation, unchanged output)
plus the flags being exercised again inside the decisive run. R9's CLI
piece is verified by inspection of the updated README in the same change.
Deliberately not covered: packaging/installation of the `notes` console
script (the entry point exists in the manifest but is not exercised;
invocation is via `main(argv)` in-process with a real transport), and
multi-user or concurrent server behavior.

### Additional implementation verification

None beyond step 6; the residual risks unique to this subtask (harness
leaking a server process or the temp `notes.db`) are handled by the
harness's teardown and verified by the suite exiting cleanly.
