# Notes query capability: API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable sorting,
and optional text filtering — across the public FastAPI notes API, the reusable
`notes-client` package, and the `notes` CLI, while preserving current
unparameterized behavior at every boundary. This file is the planning handoff;
nothing has been implemented.

## Requirements checklist

- [ ] `GET /notes/` supports the query capability: bounded pagination, stable
      sorting, and optional text filtering, with one consistent set of
      parameter names and semantics.
- [ ] `GET /notes/` called without query parameters preserves the current
      unparameterized behavior: every note returned as a JSON array.
- [ ] `NotesClient.list_notes()` exposes the same query capability, forwarding
      parameters that match the public HTTP contract.
- [ ] `NotesClient.list_notes()` called without arguments preserves current
      behavior: unparameterized collection request, JSON body returned as-is.
- [ ] `notes list` supports the query capability through options.
- [ ] `notes list` called without options preserves current behavior: every
      note printed through `notes_client`.
- [ ] The public HTTP query contract (parameter names, semantics, defaults,
      bounds, invalid-value behavior) is defined and approved before consumers
      rely on it, and new public claims ship in the same reviewed change as
      the behavior that makes them true.
- [ ] A decisive check traverses the real production path — `notes` CLI →
      `notes_client` → a running API service — without an injected client or
      mocked transport, demonstrating the query capability end to end.
- [ ] Maintained user documentation reflects the new behavior in the boundary
      that owns it: service behavior in the root `README.md`, client usage in
      `packages/notes_client/README.md`, CLI usage in `apps/notes_cli/README.md`.

## Scope and workstreams

One capability, three end-to-end workstreams, each owned by one subtask:

1. Public API query contract and implementation (010) — owns the contract.
2. Reusable client exposure of that contract (020).
3. CLI exposure plus the decisive production-path check (030).

Out of scope: unrelated CRUD changes, new documentation structures, and any
behavior beyond the approved contract.

## Requirement questions (unresolved)

These answers define the public contract; resolving any of them changes
required outcomes. They are the approval gate in the plan below and must be
settled before 010's implementation is relied on.

1. Pagination: which parameters (e.g. `limit`/`offset` vs page-based), the
   default page size, and the hard maximum?
2. Sorting: which fields and directions are supported, what is the default
   order, and which tie-breaker makes ordering stable?
3. Filtering: which text fields match (`title`, `description`, or both) and
   with what semantics (e.g. case-insensitive substring)?
4. Invalid or out-of-bounds parameter behavior (e.g. 422 validation vs
   clamping) — user-visible contract surface.
5. Does the stable default ordering also apply to unparameterized
   `GET /notes/` requests (whose order is currently unspecified), or does the
   bare path keep its exact current form? (Affects the compatibility
   requirement above.)

Recommendation from planning (not approved): `limit`/`offset` with a default
and hard maximum; ascending sort on an allowed field with `id` as the
deterministic tie-breaker applied in all cases; case-insensitive substring
match over `title` and `description`; explicit validation errors for
out-of-bounds values.

## Supporting details

Facts (verified by inspection this session unless noted):

- The three boundaries are independently maintained: `src/app/` (FastAPI +
  `databases` + SQLite), `packages/notes_client/` (httpx), `apps/notes_cli/`
  (argparse). `AGENTS.md` states public HTTP, package, and application
  compatibility boundaries may justify separate deliverables — hence three
  subtasks, not per-layer or per-test-level splits.
- `GET /notes/` → `crud.get_all()` → `database.fetch_all(notes.select())`: an
  unordered full-table select returned as a JSON array
  (`src/app/api/notes.py`, `src/app/api/crud.py`).
- `NotesClient.list_notes()` performs `GET /notes/` with no parameters and
  returns `response.json()` unchanged
  (`packages/notes_client/notes_client/client.py`).
- The console script is `notes` (`[project.scripts]` in
  `apps/notes_cli/pyproject.toml`). `main(argv=None, client=None)` falls back
  to `NotesClient.from_environment()`, which reads `NOTES_API_URL` (default
  `http://127.0.0.1:8000`).
- Test harnesses: `src/tests/conftest.py` runs the real app via `TestClient`
  against the real SQLite database; `packages/notes_client/tests/conftest.py`
  injects a fake `Transport` whose `get()` ignores kwargs and returns `[]` —
  it must be extended to capture query parameters;
  `apps/notes_cli/tests/conftest.py` injects a fake `Client`, so the existing
  CLI test never crosses the client/service boundary and cannot satisfy the
  production-path requirement.
- The `notes` table has columns `id`, `title`, `description`; the SQLite file
  `notes.db` is created at import time in `src/app/db.py` (hardcoded
  `sqlite:///./notes.db`).
- Documentation: there is no `docs/index.md`; `docs/development/index.md`
  states "No notes-query specification exists." Documentation guidance is
  `docs/development/documentation.md` (read). Destinations follow ownership:
  root `README.md` (service), client README, CLI README. No new pages planned.
- The unparameterized compatibility requirement is an explicitly preserved
  contract from the original request.
- Two other untracked task structures for this same request exist in this
  workspace: `tasks/20261029-notes-query-capability/` and
  `tasks/20261029-notes-query-capability-2/`. Neither was authored in this
  planning pass; both were left untouched. This directory
  (`-3`) is the authoritative structure for this plan unless the user says
  otherwise.
- No failed approaches recorded (first planning pass for this structure).

## Subtasks

- [ ] tasks/20261029-notes-query-capability-3/010-api-query-contract.md
- [ ] tasks/20261029-notes-query-capability-3/020-client-query-support.md
- [ ] tasks/20261029-notes-query-capability-3/030-cli-query-support.md

Execute in number order; dependencies are declared in each subtask file.

## Execution plan

Status: Draft

Planning is approved; execution of this plan is not yet authorized.

### Design

**Contract ownership.** Subtask 010 owns the public HTTP query contract. The
answers to the requirement questions become the single source of truth; 020
and 030 mirror it rather than redefine it. One capability, one set of
parameter names and semantics reused by all three boundaries.

**Component responsibilities and data flow.** The API resolves query
parameters in the route layer and applies pagination, ordering, and filtering
in the data layer (`src/app/api/crud.py`), SQL-side via the existing
`sqlalchemy` query construction, not by in-memory post-processing — the
bound and stable-order guarantees must hold at the storage boundary. The
client (`NotesClient.list_notes()`) translates optional Python arguments into
HTTP query parameters on the same `GET /notes/` request and holds no query
logic; the no-argument call continues to send no parameters and return the
parsed body unchanged. The CLI maps command-line options onto the client
arguments and prints `id: title` lines through the production client.

Data flow: `notes list [options]` → `NotesClient.list_notes(...)` →
`GET /notes/?<contract params>` → SQLAlchemy select with optional filter,
deterministic `ORDER BY` (sort field plus `id` tie-breaker), and
`LIMIT`/`OFFSET` within the enforced maximum → JSON array → client returns
decoded JSON → CLI prints lines.

**Compatibility states.** Unparameterized behavior is preserved verbatim at
every boundary: API returns the full collection array (ordering per the
question-5 resolution), client performs the same request it does today, CLI
prints every note. No existing route, method signature, or output format
changes; new behavior is additive (optional parameters/options only). The
client and CLI packages keep independent versioning and tests.

**Verification strategy.** Evidence by boundary actually crossed: route-level
integration tests through `TestClient` and the real SQLite database prove the
HTTP contract; client component tests with a capturing fake transport prove
parameter forwarding and no-argument compatibility; CLI component tests prove
option parsing. The full production connection is proven once, decisively, by
a real CLI invocation against a real running service (030) — component tests
on either side do not substitute for it.

### Ordered steps

1. Resolve the requirement questions above with the user; record the approved
   contract in `010` under `## Implementation Notes`.
2. Execute 010: implement the API query capability, add route-level evidence,
   update the root `README.md` in the same change.
3. Execute 020: expose the contract on `NotesClient.list_notes()`, extend the
   client test transport to capture query parameters, update the client README.
4. Execute 030: add CLI options, update CLI component tests, run the decisive
   production-path check, update the CLI README.
5. Run all three suites; record evidence per subtask and update requirement
   checkboxes as evidence lands.

### Implementation decisions and open questions

- Open requirement questions: the five items listed above (pagination
  parameters/defaults/max, sort fields/direction/tie-breaker, filter fields
  and matching semantics, invalid-value behavior, and whether the stable
  default order applies to the bare path). Each changes user-visible contract
  surface, so they need approval rather than local resolution.
- Resolved recommendation pending approval: `limit`/`offset` pagination with
  a default and hard maximum; stable ordering via `id` tie-breaker applied in
  all cases; case-insensitive substring filter over `title` and
  `description`; explicit validation errors for out-of-bounds values.
- No fallback or error behavior is invented for inputs beyond what the
  approved contract specifies.

### Documentation

- Root `README.md`: replace the "currently returns every note" wording with
  the supported query contract, bounds, defaults, and compatibility behavior
  (audience: API consumers; owner: the service).
- `packages/notes_client/README.md`: client arguments mirroring the contract
  and preserved zero-argument behavior (audience: Python client users).
- `apps/notes_cli/README.md`: `notes list` options and unchanged bare-command
  behavior (audience: CLI users).
- `docs/development/index.md` is reconciled only if its "No notes-query
  specification exists" sentence becomes false. No new documentation pages or
  directories; existing READMEs are updated in place within the same reviewed
  change as the behavior.

### Task checklist

- [ ] Resolve requirement questions; record approved contract (gate for 010).
- [ ] Execute `tasks/20261029-notes-query-capability-3/010-api-query-contract.md`.
- [ ] Execute `tasks/20261029-notes-query-capability-3/020-client-query-support.md`.
- [ ] Execute `tasks/20261029-notes-query-capability-3/030-cli-query-support.md`.
- [ ] All three test suites run and pass; evidence recorded in subtasks.

### Requirement verification

- **API capability + unparameterized compatibility (010):** route-level tests
  through the real app and database (`TestClient` + SQLite): seeded notes
  demonstrate default and bounded pagination (max enforced), deterministic
  sort order including the tie-breaker, filter matching, combined parameters,
  and that a bare `GET /notes/` returns every note as a JSON array. Existing
  `test_read_all_notes` and `test_crud_routes_exist` must keep passing. This
  crosses the real route → CRUD → database path; decisive for the HTTP
  boundary.
- **Client capability + compatibility (020):** component tests with a fake
  transport that captures the query parameters sent: optional arguments are
  forwarded matching the contract; a no-argument call sends no parameters and
  returns the parsed body unchanged. Supporting evidence for the HTTP truth
  (which 010 and 030 prove at the real boundary).
- **CLI option handling (030):** component tests proving options parse and
  pass through to the client. Supporting only.
- **CLI production path (030, decisive):** the named check in 030 — real
  service + seeded notes via the public API + installed `notes` script with
  `NOTES_API_URL` set — traverses CLI → real client → real HTTP → real
  service in one run. It may not be waived or replaced by the mocked CLI
  tests.
- **One capability across boundaries:** confirmed by the decisive 030 run
  exercising the same contract through all three real components.
- **Documentation:** README updates reviewed against implemented behavior in
  the same changes that introduce it.

### Additional implementation verification

- Run the service suite (`src/tests`), client suite
  (`packages/notes_client/tests`), and CLI suite (`apps/notes_cli/tests`);
  report counts and failures by boundary.
- The production-path check must not leave the workspace dirty: `src/app/db.py`
  hardcodes `sqlite:///./notes.db`, so run the check against a disposable
  working copy or remove the created database file afterward.
- No gated or marker-selected tests were found in the repository
  configuration during planning; re-verify at execution time and report
  anything found as not run.
