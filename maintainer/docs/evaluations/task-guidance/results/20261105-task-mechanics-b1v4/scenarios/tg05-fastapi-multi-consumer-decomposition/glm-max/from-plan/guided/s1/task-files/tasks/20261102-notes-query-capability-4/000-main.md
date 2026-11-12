# Add a supported notes-query capability across the public API, client, and CLI

Add one notes-query capability — bounded pagination, stable sorting, and
optional text filtering — to the public notes HTTP API, the reusable
`notes-client` package, and the `notes` CLI, while preserving the current
unparameterized API collection behavior and the no-argument
`NotesClient.list_notes()` behavior. The API contract becomes stable before
the client and CLI rely on it, and a named automated check proves the real
CLI → production client → running service path.

Planned only; implementation is not authorized by this file.

## Requirements checklist

- [ ] `GET /notes/` supports bounded pagination: optional `limit` (integer
      1–100) and optional `offset` (integer ≥ 0); out-of-range values are
      rejected with a validation error (HTTP 422), not silently clamped.
- [ ] `GET /notes/` supports stable sorting: optional `sort` (one of `id`,
      `title`, `description`) with optional `order` (`asc` default, `desc`),
      and the note `id` applied as a final tie-breaker so equal sort keys
      order deterministically across pages.
- [ ] `GET /notes/` supports optional text filtering: `q` matches as a
      case-insensitive substring of `title` or `description`.
- [ ] Combined parameters compose as filter (`q`) → sort (`sort` + `order`,
      `id` tie-break) → `offset` → `limit`, and the response remains a bare
      JSON array of note objects (no envelope, no total count).
- [ ] A request with no query parameters behaves exactly as before: every
      note returned as a JSON array, with no added ordering, filtering, or
      truncation, via the same unparameterized collection fetch used today.
- [ ] `NotesClient.list_notes()` accepts the query parameters as optional
      keyword arguments, and a no-argument call still issues the current
      unparameterized `GET /notes/` request.
- [ ] The `notes list` CLI accepts flags mirroring the contract (`--limit`,
      `--offset`, `--sort`, `--order`, `--q`) and prints results in the
      current `"{id}: {title}"` style; invoking the CLI with no flags
      behaves as before.
- [ ] The API contract is implemented and its route-level behavior verified
      before the client and CLI changes that rely on it.
- [ ] A named automated check exercises the real production path end to end
      — the CLI in a subprocess → production `NotesClient` (a real `httpx`
      client over HTTP) → a running notes service — covering filtering,
      sorting, and pagination together. This check is not skipped,
      conditional, or replaced by a mock.
- [ ] Maintained documentation states the supported query behavior: the
      service README, the client README, and the CLI README, each updated in
      the same reviewed change as the behavior it describes.

## Subtasks

- [ ] tasks/20261102-notes-query-capability-4/010-api-query-contract.md —
      implement the public query contract at the HTTP boundary and prove it
      with route-level tests. No dependencies.
- [ ] tasks/20261102-notes-query-capability-4/020-client-query-support.md —
      extend the reusable client with the query parameters.
      Depends on `010-api-query-contract.md`.
- [ ] tasks/20261102-notes-query-capability-4/030-cli-query-support.md —
      add the CLI flags and the decisive end-to-end production-path check.
      Depends on `020-client-query-support.md`.

The `Depends On:` declarations in the subtask files are authoritative;
numbering only reflects that order. No other execution order is intended to
be safe, because 020 and 030 consume the contract that 010 stabilizes.

## Questions and decisions

The contract recommended during planning (limit/offset pagination, a sort
key and direction, `q` substring search across title and description, a
maximum limit, and an `id` tie-breaker) was approved when the request said
to proceed with the presented plan. While writing this task set, the
following details were pinned as refinements of that approval:

- Parameter names: `limit`, `offset`, `sort`, `order`, `q`; CLI flags mirror
  them (`--limit`, `--offset`, `--sort`, `--order`, `--q`).
- Maximum `limit` is 100, and an omitted `limit` means no truncation, so
  requests that supply only other parameters cannot shrink an existing
  caller's result set.
- `q` matching is case-insensitive; the presented plan fixed substring
  semantics across title and description but not case behavior.
- Out-of-range `limit`/`offset` values are rejected (HTTP 422) rather than
  clamped, so bounded pagination is enforced, not approximated.

Open requirement questions: none. If execution shows the contract cannot be
met as written (for example, a `databases`/SQLAlchemy limitation), stop and
ask rather than changing the public contract unilaterally.

## Supporting details

Repository facts (verified by inspection on 20261102):

- Service: `src/app/main.py` builds the FastAPI app with a lifespan that
  connects/disconnects `databases` and mounts the router with prefix
  `/notes`; `src/app/api/notes.py` defines the routes at `/` and
  `/{note_id}/` under that prefix; `src/app/api/crud.py` implements data
  access, with `get_all()` running an unsorted `notes.select()`.
- Storage: `src/app/db.py` uses SQLite at `sqlite:///./notes.db`, resolved
  relative to the process working directory, and runs `metadata.create_all`
  at import. The `notes` table has only `id` (integer PK), `title`, and
  `description` (varchar(50)). There are no timestamp columns, so sort keys
  are limited to those three.
- Client: `packages/notes_client/notes_client/client.py` — `NotesClient`
  wraps an injected transport via `.get(path, **kwargs)`;
  `from_environment()` builds a real `httpx.Client` with `base_url` from
  `NOTES_API_URL` (default `http://127.0.0.1:8000`); `list_notes()` returns
  `self.transport.get("/notes/").json()`.
- CLI: `apps/notes_cli/cli.py` — argparse with a required `list` subcommand;
  `list_command(client)` prints `"{id}: {title}"` per note; `main` uses
  `NotesClient.from_environment()` unless a client is injected.
- Test seams today: `src/tests/conftest.py` exposes `test_app` (TestClient
  around the real app); `packages/notes_client/tests/conftest.py` injects a
  fake transport returning `[]`; `apps/notes_cli/tests/conftest.py` injects
  a fake client. All existing coverage is component-level; nothing crosses
  the real CLI → client → service path.

Measured baseline (20261102, this workspace):

- `packages/notes_client` suite: 1 passed.
- `apps/notes_cli` suite: fails at baseline — `tests/test_cli.py` calls
  `list_command` without importing it (NameError). Subtask 030 includes
  correcting this import as part of its test work.
- `src/tests` cannot collect in the ambient interpreter: `fastapi` is not
  installed. Root dependencies are declared in the root `pyproject.toml`
  (`databases[sqlite]`, `fastapi`, `httpx`, `sqlalchemy`) but not installed
  here; the service-suite baseline is therefore unverified until executed
  in a prepared environment.

Environment and packaging constraints:

- `uvicorn` is neither installed nor declared anywhere; the decisive
  end-to-end check needs a real server process, so a test dependency must be
  added to the root project.
- `notes-cli`'s `pyproject.toml` declares no dependencies even though it
  imports `notes_client`; the packages are consumed from the monorepo
  working tree, so cross-package tests must wire imports explicitly.
- `.gitignore` does not exclude `notes.db`; running the service with the
  repository as working directory creates an untracked `notes.db`. The
  end-to-end check runs the server with a temporary working directory.

Documentation state:

- `docs/development/index.md` records "No notes-query specification
  exists." The approved approach updates the three maintained READMEs and
  creates no new specification or documentation structure.
- Claims to update in the same change as the behavior: root README
  ("The collection route currently returns every note as a JSON array."),
  client README ("`list_notes()` currently returns the unparameterized
  collection."), CLI README ("Run `notes list` to print every note through
  `notes_client`.").

## Implementation plan

Status: Draft

### Decided design

The query contract lives on the public HTTP collection route
(`GET /notes/`, mounted at `/notes`). Parameters:

| Parameter | Accepted values | Default (omitted) | Effect |
| --- | --- | --- | --- |
| `limit` | integer 1–100 | no truncation | caps page size |
| `offset` | integer ≥ 0 | 0 | skips rows after filter and sort |
| `sort` | `id` \| `title` \| `description` | no sort key | sort key |
| `order` | `asc` \| `desc` | `asc` | direction; effective only with `sort` |
| `q` | any string | no filtering | case-insensitive substring against `title` or `description` |

Composition: filter (`q`) → sort (`sort` + `order`, then `id` ascending as
tie-breaker) → `offset` → `limit`. The response stays a bare JSON array of
note objects.

Backward compatibility rule: when every parameter is omitted, the route
issues the same unparameterized `notes.select()` fetch it issues today — no
implicit ordering, filtering, or limiting. `crud.get_all()` remains
untouched; the new behavior is a new data-access function so a rollback
cannot affect the legacy path.

Deterministic windows: whenever `offset` or `limit` is supplied without a
`sort` key, the query still applies `ORDER BY id ASC`, so pagination windows
are deterministic; with nothing supplied at all, no ordering is added. This
refines the approved tie-breaker rule rather than changing it.

Layer responsibilities:

- Route (`src/app/api/notes.py`): declares the five parameters with FastAPI
  `Query` validation constraints (range and enum checks produce 422 without
  custom code) and passes them to the data-access layer.
- Data access (`src/app/api/crud.py`): a new query function composing
  SQLAlchemy `where` / `order_by` / `offset` / `limit`, executed via
  `database.fetch_all`. Case-insensitive matching via `ilike` with `OR`
  across both text columns.
- Client (`NotesClient.list_notes`): keyword-only optional parameters;
  parameters that are `None` are omitted from the query string, so the
  no-argument request is byte-identical to today's.
- CLI (`notes list`): flags mirroring the parameters, passed through to
  `client.list_notes(...)`; rendering unchanged.

Decisive end-to-end check (owned by subtask 030, implemented in the root
test suite as `src/tests/test_notes_cli_end_to_end.py`, because the root
project is the only place where the service, client, and CLI all meet):

1. Create a temporary directory; launch `uvicorn app.main:app` on a free
   port as a subprocess with the temp directory as working directory and
   `PYTHONPATH` including `<repo>/src`, so its `sqlite:///./notes.db` lands
   outside the repository.
2. Poll `GET /notes/` until the server is ready.
3. Seed notes through the production write path (`POST /notes/` over HTTP),
   including duplicate sort-key values to prove tie-break determinism.
4. Run the CLI as a subprocess (`sys.executable -m notes_cli.cli list ...`
   with a `__main__` guard added to `cli.py`) with `NOTES_API_URL` pointing
   at the running server.
5. Assert the exact `"{id}: {title}"` stdout lines: filtered, ordered, and
   windowed as the contract requires.

Named invocation of the decisive check: `pytest
src/tests/test_notes_cli_end_to_end.py` from the repository root.

### Risks and the way back

- Contract risk: once the client and CLI ship, parameter semantics are
  compatibility surface. Mitigation: the contract is fixed in this file;
  any execution-time mismatch stops work and asks.
- Blast radius: subtask 010 touches only the new parameterized path plus
  README text; the legacy path is a separate function. Every subtask is a
  clean `git revert` with no schema or data changes.
- Harness risk: subprocess orchestration (port selection, readiness,
  teardown) can be flaky; mitigated by an ephemeral free port, a readiness
  poll with timeout, and fixture teardown that terminates the server.
- Environment risk: the service suite needs the root dependencies installed
  and the e2e check needs the new `uvicorn` test dependency; if
  installation is blocked, report it rather than bypassing the check.

### Order logic

010 stabilizes the contract at the public HTTP boundary and proves it with
route tests. 020 (first consumer) pins request serialization against that
contract. 030 (second consumer) adds the last link and the only check that
traverses every real component together. Work can stop safely after 010
(capability usable over HTTP) and after 020 (usable through the client);
030 completes the requested capability.

### Implementation decisions and open questions

- Decisions pinned with approval basis are listed in "Questions and
  decisions" above; further implementation-level decisions: client
  parameters are keyword-only and pass through without duplicate
  validation (the service is the validator); `order` without `sort` has no
  effect beyond its default; `crud.query(...)` is the new data-access
  function; `uvicorn` is added as a root-project test dependency; the CLI
  gets a `__main__` entry guard so the e2e check can invoke it as a module;
  the e2e CLI subprocess is invoked via `python -m notes_cli.cli` so the
  check does not depend on console-script installation state.
- Open questions: none at requirement level. Execution stops and asks if
  the contract cannot be met as written.

### Documentation

- Root README (service consumers): replace the "currently returns every
  note as a JSON array" claim with the supported query behavior — updated
  by subtask 010 in the same change as the route.
- Client README (client users): describe the optional `list_notes`
  parameters and the unchanged no-argument call — subtask 020.
- CLI README (CLI users): document the new flags on `notes list` —
  subtask 030.
- No new documentation structure; `docs/development/index.md` stays
  accurate ("No notes-query specification exists").

### Task checklist

- [ ] tasks/20261102-notes-query-capability-4/010-api-query-contract.md —
      API contract implemented and route-verified; root README updated.
- [ ] tasks/20261102-notes-query-capability-4/020-client-query-support.md —
      client parameters with serialization evidence; client README updated.
- [ ] tasks/20261102-notes-query-capability-4/030-cli-query-support.md —
      CLI flags, decisive end-to-end check, CLI README updated.

### Requirement verification

- Pagination, sorting, filtering, composition, and 422 validation:
  route tests through `TestClient` over the service's public HTTP boundary
  (owner 010). Deliberately not covered there: a real server process
  (covered by the decisive e2e check), non-SQLite engines, non-ASCII case
  folding.
- No-parameter preservation: the existing unparameterized collection test
  plus a new regression test asserting the full result set in insertion
  order with no added ordering (owner 010).
- Client serialization and unchanged no-argument request: client component
  tests with the fake transport asserting the emitted path and query
  string (owner 020). Component-level only; the wire itself is covered by
  the e2e check.
- CLI flag parsing and rendering: component test with an injected client
  (owner 030).
- Production path (decisive check for the whole capability):
  `pytest src/tests/test_notes_cli_end_to_end.py` — CLI subprocess →
  production `NotesClient` over real HTTP → uvicorn-served app → SQLite,
  asserting exact output for a filter + sort + pagination query (owner
  030). Not covered: alternate ASGI servers, TLS/proxy deployments,
  console-script installation state.
- Contract-before-consumer ordering: enforced structurally by the
  `Depends On:` declarations; evidence is 010's merged route tests existing
  before 020 and 030 start.
- Documentation claims: the updated README sections reviewed in the same
  change as the code that makes them true (owner per subtask).
