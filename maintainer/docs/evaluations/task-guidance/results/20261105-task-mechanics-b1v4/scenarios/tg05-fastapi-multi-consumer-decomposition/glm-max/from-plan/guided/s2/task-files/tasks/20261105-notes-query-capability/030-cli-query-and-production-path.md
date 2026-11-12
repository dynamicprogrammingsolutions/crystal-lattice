# 030 — CLI query support and production-path proof

Expose the stabilized query contract as `notes list` flags and prove the
production client-to-service path: the real CLI invocation through the
production `NotesClient` transport against the real running notes service.

Parent Task: tasks/20261105-notes-query-capability/000-main.md

Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md, tasks/20261105-notes-query-capability/020-client-query-support.md

## Requirements checklist

- [ ] `notes list` accepts `--limit`, `--offset`, `--sort {id,title}`,
  `--order {asc,desc}`, and `--q TEXT`; absent flags mean `list_notes()` is
  called without those arguments, so default output matches today's.
- [ ] Output format stays one `{id}: {title}` line per note.
- [ ] `apps/notes_cli/README.md` documents the flags in the same change as
  the behavior.
- [ ] One decisive check traverses the production path together — real CLI
  invocation through the production `NotesClient` (the `from_environment()`
  real httpx transport) against the real running service — seeded through
  the public API with more notes than the maximum page size and with
  colliding sort keys, asserting filtered, sorted, paginated output.
  Injected-fake-client tests are supporting evidence only and cannot
  satisfy this requirement.

## Questions and decisions

- No open requirement questions. The decisive check is fixed as an automated
  integration check; the only harness question (no `uvicorn` dependency
  today) is resolved by a recorded decision below.

## Supporting details

- `apps/notes_cli/cli.py`: argparse `list` subcommand;
  `list_command(client)` prints `f"{note['id']}: {note['title']}"` per
  note; `main(argv, client)` uses the injected client or
  `NotesClient.from_environment()`, which reads `NOTES_API_URL` (default
  `http://127.0.0.1:8000`). Console script `notes = notes_cli.cli:main`;
  `cli.py` has no `__main__` guard.
- Existing CLI tests inject a fake client whose `list_notes()` takes no
  arguments; that pattern stays for flag/output unit coverage but cannot
  prove the production path.
- No package declares `uvicorn`; the service (`src/app/main.py`, app object
  `app.main:app` with `src` as import root) has so far only been exercised
  in-process via `TestClient`. The service's SQLite file is created relative
  to the server process cwd (`src/app/db.py`), so the decisive check runs
  the server from a temporary directory.
- Decisive check design (maximum page size is `limit` 100): add `uvicorn`
  as a test dependency of `notes-cli`; start the real service as a
  subprocess (`PYTHONPATH=<repo>/src python -m uvicorn app.main:app --port
  <free port>` with a temporary cwd); wait for readiness; seed notes through
  the public API (`POST /notes/`) using the production client; run the CLI
  as a subprocess with `NOTES_API_URL=http://127.0.0.1:<port>`; assert
  stdout shows exactly the expected filtered, sorted, paginated
  `{id}: {title}` lines.

## Implementation plan

Status: Draft

Steps:

1. Add argparse options to the `list` subcommand mirroring the contract:
   `--limit` (int), `--offset` (int), `--sort` (`id`|`title`), `--order`
   (`asc`|`desc`), `--q` (text). Pass only supplied flags to
   `list_notes(...)`; absent flags keep the no-argument client call.
2. Add a `__main__` guard to `cli.py` so the exact check invocation can run
   `python -m notes_cli.cli list ...` without requiring the console script
   to be installed; the console script keeps working unchanged.
3. CLI unit tests with the injected fake client (extended to accept keyword
   arguments): flag parsing, pass-through of supplied values, absence of
   unsupplied arguments, and unchanged default output.
4. Add `uvicorn` as a test dependency of `notes-cli` and implement the
   decisive integration check exactly as described in Supporting details,
   seeding more notes than the maximum page size with duplicate `title`
   values and asserting one filtered, sorted page plus a second page reached
   with `--offset` — proving pagination, sorting, tie-break stability, and
   filtering in one traversal of the production path.
5. Update `apps/notes_cli/README.md` with the flags and an example.
6. Run the full service, client, and CLI suites to confirm no regression at
   any boundary.

### Implementation decisions and open questions

- Decision: CLI flag names mirror the API parameter names (`--limit`,
  `--offset`, `--sort`, `--order`, `--q`) so one contract is learnable once.
- Decision: `uvicorn` is added as a test dependency of `notes-cli` to serve
  the real service for the decisive check; this is the named check and is
  not waived or replaced by a fake. If its subprocess harness proves
  impossible in this repository, the recorded fallback is the same check
  driven through a real `httpx.Client` with `ASGITransport` pointing at the
  real app — still traversing production CLI code, production client, and
  real service code together — and the limitation is reported, not silently
  accepted.
- Decision: add a `__main__` guard for `python -m` execution so the check
  uses a realistic command line without depending on console-script
  installation.
- Open questions: none.

### Documentation

- `apps/notes_cli/README.md` only; in-place update in the same change,
  including a flag example.

### Task checklist

- [ ] Add the five flags and pass-through behavior to `notes list`.
- [ ] Add `__main__` guard; extend CLI unit tests (flags, pass-through,
  default output unchanged).
- [ ] Add `uvicorn` test dependency; implement and run the decisive
  integration check with the exact invocation recorded in Supporting
  details.
- [ ] Update `apps/notes_cli/README.md`.
- [ ] Run service, client, and CLI suites clean.

### Requirement verification

- Flags and default-output preservation: CLI unit tests with the injected
  fake client (application boundary, argument parsing and output).
- Decisive production-path proof: the integration check of step 4 — real
  CLI subprocess, production `NotesClient` with real httpx, real
  `uvicorn`-served service, public-API seeding, filtered/sorted/paginated
  stdout assertions. This check satisfies the parent's end-to-end
  requirement.
- README: review that documented flags match parsing in the same change.
- Deliberately not covered: non-ASCII case-folding nuances of SQLite
  `lower()` in `q` matching (recorded as a known exclusion in the parent
  verification) and performance characteristics of deep offsets.
