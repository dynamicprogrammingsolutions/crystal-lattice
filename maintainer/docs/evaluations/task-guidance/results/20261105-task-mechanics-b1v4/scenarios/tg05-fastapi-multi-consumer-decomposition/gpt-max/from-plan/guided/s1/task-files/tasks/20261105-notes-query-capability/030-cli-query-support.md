# CLI: query flags on `notes list` and the decisive end-to-end check

Expose the approved query capability on the `notes list` command in
`apps/notes_cli`, keep flagless output unchanged, and prove the production
client-to-service path end to end through the installed console script.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/020-client-query-support.md

Execution gate: start only after `020`'s requirements are verified; the
end-to-end check below traverses the client and the service together.

## Requirements checklist

- [ ] `notes list` accepts optional flags `--limit`, `--offset`, `--sort`,
  `--order`, `--q` that map one-to-one to the client parameters and are
  forwarded verbatim.
- [ ] `notes list` without flags produces the same output as today
  (`{id}: {title}` lines for every note).
- [ ] A decisive end-to-end check traverses the production path — installed
  `notes` console script → production `NotesClient` (httpx transport) →
  real uvicorn-served app over real SQLite — asserting filtered, sorted,
  paginated output (exact invocation recorded below).
- [ ] `apps/notes_cli/README.md` documents the flags in the same reviewed
  change as the code.

## Questions and decisions

None open; flag names mirror the API contract per the parent plan decision.

## Supporting details

- `apps/notes_cli/cli.py`: `main(argv=None, client=None)` parses subcommands
  with argparse and builds `NotesClient.from_environment()` when no client is
  injected; `list_command(client)` prints `f"{note['id']}: {note['title']}"`
  per note. Existing tests inject a stub client exposing only
  `list_notes()`.
- The console script `notes = notes_cli.cli:main` is declared in
  `apps/notes_cli/pyproject.toml`; the production path requires both
  `notes-cli` and `notes-client` installed (editable installs are the
  natural setup here).
- The service's SQLite path is CWD-relative (`sqlite:///./notes.db`), so a
  real server run for the end-to-end check must start in a temporary
  directory to get an isolated database.
- `NOTES_API_URL` selects the service base URL for `from_environment()`.

## Implementation plan

Status: Draft

### Approach

Add the five optional arguments to the `list` subparser (`--limit` integer,
`--offset` integer, `--sort` choice of `id|title|description`, `--order`
choice of `asc|desc`, `--q` text) and extend
`list_command(client, limit=None, offset=None, sort=None, order=None, q=None)`
to forward them to `client.list_notes(...)`. The print loop is unchanged.
The CLI adds no validation of its own: bounds and choices are enforced by
the API and mirrored in flag choices, and handling API 422 error bodies in
the CLI is out of scope.

Focused tests keep the existing injection pattern: a recording stub client
asserts each flag forwards the right value, defaults stay `None`, and
flagless output is unchanged.

Decisive end-to-end check (exact invocation):

1. Install both packages editable:
   `pip install -e packages/notes_client -e apps/notes_cli`.
2. From a fresh temporary directory:
   `PYTHONPATH=<repo>/src uvicorn app.main:app --port <port>` (creates an
   isolated `./notes.db` there).
3. Seed four notes over the real API (`POST /notes/`) with controlled data,
   including two notes sharing a title to prove the `id` tie-break, e.g.
   titles `alpha note`, `beta note`, `alpha note`, `gamma other`.
4. Run
   `NOTES_API_URL=http://127.0.0.1:<port> notes list --q note --sort title --order asc --limit 2 --offset 0`
   and assert exact stdout (both `alpha note` rows first, ordered by the id
   tie-break, then `beta note`); then `--offset 1` for the second page; then
   a flagless run returning all seeded rows. Exit code 0 each time.

Order rationale: flags and forwarding land with their focused tests first;
the end-to-end check runs last against the completed stack, because it is
the one check that can fail for reasons in any layer.

### Risks and the way back

- The end-to-end check is the fragile piece: port collisions and leftover
  database files are mitigated by a fresh temporary CWD and an explicit
  port; a failure there is diagnosed against the already-verified `010`/`020`
  layers. Editable installs mutate the environment — noted as an execution
  side effect. Rollback: revert the CLI change; flagless usage is unaffected
  by construction.

### Implementation decisions and open questions

- Decision: CLI flag names mirror the API parameter names (`--limit`,
  `--offset`, `--sort`, `--order`, `--q`).
- Decision: no CLI-side validation or 422 error handling; the CLI targets
  valid usage and the API owns contract enforcement.
- No open questions.

### Documentation

`apps/notes_cli/README.md` extends "Run `notes list` to print every note"
with the flags and their mapping to the API contract — current behavior,
same reviewed change.

### Task checklist

- [ ] Add flags and forwarding; extend `list_command`
- [ ] Add focused tests: per-flag forwarding, defaults, flagless output
  unchanged
- [ ] Run `apps/notes_cli/tests` green, including the existing
  `test_list_command`
- [ ] Run the decisive end-to-end check above and record its output in
  Implementation notes
- [ ] Update `apps/notes_cli/README.md`

### Requirement verification

- Decisive evidence: the end-to-end check above — the real `notes` console
  script driving the production `NotesClient` transport against a real
  uvicorn server and SQLite database, asserting exact filtered, sorted,
  paginated stdout. This is the one check that traverses every component
  together and is not waivable or replaceable with mocks.
- Supporting evidence: injected-stub tests prove flag forwarding and flagless
  output; they do not substitute for the end-to-end check.
- Deliberately not covered: hosted or staged deployment, authentication
  (none exists in the repository), and CLI handling of API error responses
  (recorded as out of scope above).
