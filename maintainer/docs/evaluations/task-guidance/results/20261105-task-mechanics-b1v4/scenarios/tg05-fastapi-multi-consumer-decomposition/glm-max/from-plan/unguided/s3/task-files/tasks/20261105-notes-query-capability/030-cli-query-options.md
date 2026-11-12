# CLI: query flags on `notes list` with end-to-end proof

Expose the approved notes-query contract on `notes list` through flags that
pass through the real `NotesClient`, preserve the no-flag invocation, and
prove the production client-to-service path with an automated end-to-end
test over a live service.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/010-api-query-endpoint.md
Depends On: tasks/20261105-notes-query-capability/020-client-query-parameters.md

## Requirements checklist

- [ ] `notes list` accepts optional flags for pagination, sorting, and text filtering mirroring the approved parent contract.
- [ ] Flags are passed through `NotesClient.list_notes()` verbatim; the CLI performs no filtering, sorting, or pagination of its own.
- [ ] A no-flag invocation produces the same output behavior as today.
- [ ] `apps/notes_cli/README.md` documents the new flags, updated in the same change as the code.
- [ ] Component evidence: the flags parse and map onto the client call (injected fake client).
- [ ] Decisive automated end-to-end check (this is the parent task's production-path proof): the real FastAPI app is served over real HTTP by uvicorn as a separate process, seeded through real HTTP requests, and the CLI `main()` runs with the real `NotesClient.from_environment()` network transport; the rendered output reflects server-side pagination, sorting, and filtering.

## Supporting details

- Current CLI (`apps/notes_cli/cli.py`): `list_command(client)` prints
  `{id}: {title}` per note; `main(argv=None, client=None)` uses argparse
  with a required `list` subcommand and no options; console script
  `notes = notes_cli.cli:main`.
- Tests (`apps/notes_cli/tests/`) inject a fake `Client` and use `capsys`;
  nothing starts a server today — the end-to-end fixture in this subtask is
  new test infrastructure.
- The service's database URL is `sqlite:///./notes.db`, relative to the
  server process's working directory, and the app creates it at import time.
  Launching uvicorn as a subprocess with a temporary working directory
  therefore yields a fresh isolated database, avoiding coupling to the
  shared file used by the API test suite.
- `NotesClient.from_environment()` targets `NOTES_API_URL`, so the fixture
  points the production client construction at the spawned server without
  code changes.
- The CLI imports `notes_client` directly; this app is the consumer whose
  path the parent task requires to be proven end-to-end.

## Implementation plan

Status: Draft

### Design

Add options to the `list` subparser — `--limit` (int), `--offset` (int),
`--sort` (str), `--query` (str) — and extend
`list_command(client, limit=None, offset=None, sort=None, query=None)` to
forward them verbatim to `client.list_notes(...)`. The rendering loop is
unchanged; the CLI injects no defaults and no client-side query work, so
the server remains the single owner of semantics.

End-to-end fixture design: start `uvicorn` as a subprocess serving the real
app with its working directory set to a temporary directory (fresh sqlite),
poll a readiness endpoint until the socket answers, seed notes through real
HTTP requests, set `NOTES_API_URL` to the spawned server, and invoke
`main(["list", ...])` with the flags under test. Assertions compare the
captured output lines to the exact expected subset — for example a
descending-title sort with a text filter sliced by `--limit` — which would
fail if the CLI filtered locally or the server ignored parameters. The
no-flag regression is covered at component level by the existing test style
plus a no-flag case.

Risks: port conflicts (bind an ephemeral free port); startup races (readiness
poll with timeout and a clear failure message); subprocess flakiness in CI
(timeout and teardown in a fixture); stray sqlite files (temporary working
directory, cleaned up); a CLI that quietly post-processes results would
pass looser assertions, which is why exact-subset assertions are required.
Rollback is reverting this subtask's commit; behavior without flags is
untouched.

### Implementation decisions and open questions

- Resolved locally: the uvicorn server runs as a subprocess with an
  isolated working directory rather than in-process, so the fixture does not
  share the suite's sqlite file and the transport is a real network socket —
  the properties the production-path proof depends on.
- Resolved locally: the CLI forwards values verbatim and adds no defaults,
  keeping semantics owned by the service.
- Open (gated on parent contract approval): flag names and whether `--sort`
  mirrors the API syntax exactly (recommended: yes, with `--query` mapping
  to the API's `q`). Nothing is implemented before they are settled.

### Documentation

- `apps/notes_cli/README.md`: document `notes list` with the new flags and
  a short example, and keep the statement of no-flag behavior. Update in the
  same reviewed change as the code; no new pages.

### Task checklist

- [ ] Confirm the parent contract decisions are approved and recorded.
- [ ] Add the argparse options and verbatim forwarding in `apps/notes_cli/cli.py`.
- [ ] Add a component test: flags parse and reach the injected fake client's `list_notes` call; a no-flag call still invokes it with no query work.
- [ ] Build the end-to-end fixture (subprocess uvicorn, ephemeral port, readiness poll, HTTP seeding, `NOTES_API_URL`, teardown).
- [ ] Add the end-to-end test: real client + CLI `main()` with pagination, sorting, and filtering flags, asserting exact rendered output; include a no-flag end-to-end or component regression.
- [ ] Update `apps/notes_cli/README.md`.
- [ ] Run the `apps/notes_cli` test suite and confirm existing tests still pass.

### Requirement verification

- The decisive production-path evidence is the end-to-end test: it
  traverses the real CLI entry point, the real `notes_client` constructed by
  `from_environment()` over a real httpx network transport, a live
  uvicorn-served instance of the real app, and its sqlite storage — the
  full production path in one automated check. No mocked client or transport
  participates in this check.
- Flag-to-client mapping is verified separately by the component test with
  an injected fake, which is supporting evidence only and is not counted as
  production-path proof.
- Deliberately not covered: the installed console script (tests invoke
  `main()` directly; the parent task lists an optional manual smoke for the
  `notes` entry point), hosted deployment, and non-sqlite engines.

### Additional implementation verification

- Optional manual smoke: start the service, run the installed `notes` script
  with flags, and confirm the output, covering the console-script entry
  point that automated tests bypass.
