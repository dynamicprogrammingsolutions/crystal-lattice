# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable sorting,
and optional text filtering — to the public HTTP API first, then to the
reusable Python client, then to the CLI, preserving current unparameterized
behavior at each boundary.

## Requirements checklist

- [ ] The notes-query capability is supported end to end: a query expressible
      at the public API can be performed from the CLI through the production
      `NotesClient`. (Owner: combination of 010 + 020 + 030; decisive check:
      the 030 end-to-end run.)
- [ ] The public HTTP contract for the query is defined, implemented, tested,
      and documented before the client or CLI depends on it. (Owner: 010;
      enforced by the dependency order between the subtasks.)
- [ ] Bounded pagination, stable sorting, and optional text filtering are
      available at each boundary: HTTP API (010), client (020), CLI (030).
- [ ] Current unparameterized behavior is preserved: `GET /notes/` without
      query parameters returns every note as a JSON array, and
      `NotesClient.list_notes()` with no arguments issues the same request as
      today. (Owner: combination of 010 and 020.)
- [ ] Maintained documentation at each boundary describes the supported query
      behavior in the same change as the code that makes it true. (Owner: 010
      for the root README, 020 for the client README, 030 for the CLI README.)

## Questions and decisions

No requirement questions are open. The contract recommendation from planning
(`limit`/`offset`/`sort`/`order`/`q`, bare-array response retained, `id`
tie-break, max limit 100) was accepted when approval to proceed was given.
Material decisions are recorded in each plan's implementation-decisions
section; changes to names, ranges, or semantics are scope changes and need
user approval.

## Supporting details

- Service: FastAPI app `app.main:app` (`src/app/main.py`), router prefix
  `/notes`. The collection route `GET /notes/` (`src/app/api/notes.py`)
  returns `crud.get_all()` verbatim: every note as a JSON array. Storage is
  SQLite through `databases` + SQLAlchemy Core (`src/app/db.py`); the `notes`
  table has only `id`, `title`, `description` — no timestamp columns, so sort
  keys are limited to these three. The database connects in the lifespan
  handler.
- Client: `packages/notes_client/notes_client/client.py` — `NotesClient`
  takes an injected transport; `list_notes()` returns
  `self.transport.get("/notes/").json()`; `from_environment()` builds a real
  `httpx.Client` from `NOTES_API_URL` (default `http://127.0.0.1:8000`).
- CLI: `apps/notes_cli/cli.py` — `notes list` prints `id: title` per note;
  `main(argv=None, client=None)` falls back to `NotesClient.from_environment()`.
- Tests: service tests use `TestClient(app)` (`src/tests/conftest.py`); client
  tests use a fake transport returning `[]`
  (`packages/notes_client/tests/conftest.py`); CLI tests use a fake client
  with a zero-argument `list_notes()` (`apps/notes_cli/tests/conftest.py`).
  No test currently starts a real server.
- Environment: no committed virtualenv or lockfile, and the system Python
  lacks the runtime dependencies (`fastapi` import fails), so execution needs
  a venv with the root project's dependencies plus editable installs of
  `packages/notes_client` and `apps/notes_cli`. `apps/notes_cli/pyproject.toml`
  declares no dependencies, so `notes-client` must be installed explicitly for
  the CLI to import. Serving the app for the end-to-end test additionally
  requires a server package (uvicorn), which no pyproject currently declares.
- Docs to update: root `README.md` (service behavior),
  `packages/notes_client/README.md`, `apps/notes_cli/README.md`.
  `docs/development/index.md` records that no notes-query specification
  exists; this work updates the READMEs and does not create a specification
  page.

## Subtasks

- [ ] tasks/20261102-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261102-notes-query-capability/020-client-query-support.md
- [ ] tasks/20261102-notes-query-capability/030-cli-query-support.md

## Implementation plan

Status: Draft

Approach: three deliverables at three independently maintained compatibility
boundaries (public HTTP, package, application — per the root `AGENTS.md`
guidance that these boundaries, not files or test levels, justify separate
deliverables). The contract is designed once and implemented first at the HTTP
boundary; the client then exposes it without changing its no-argument
behavior; the CLI finally exposes flags and proves the production path.

Order logic: 010 must complete (implementation, HTTP-boundary tests, and README)
before 020 starts, because the client and CLI must not encode an unstable
contract; 030 depends on 020 because the CLI calls the client. Each subtask is
independently shippable at its own boundary and leaves prior behavior intact,
so work can stop safely after any subtask.

Risks and the way back:

- Contract drift across three packages with no shared code: the service is the
  single contract owner; the READMEs state the contract; the 030 end-to-end
  test exercises the real combination and catches drift on that path.
- Breaking the unparameterized contract: 010 keeps the existing
  `crud.get_all()` route branch for parameter-free requests, so today's
  behavior is untouched. Each subtask is additive (route/crud additions,
  client signature extension, CLI flags), so the way back is reverting that
  subtask's changes.

### Implementation decisions and open questions

- Query parameters on `GET /notes/`: `limit` (optional int, 1–100 inclusive;
  absent = unbounded), `offset` (optional int, >= 0, default 0), `sort` (one
  of `id`, `title`, `description`; default `id`), `order` (`asc` or `desc`;
  default `asc`), `q` (optional text; case-insensitive literal substring match
  against `title` or `description`, with SQL LIKE wildcards escaped).
  Contract-violating values return 422.
- The response stays a bare JSON array of `{id, title, description}` objects;
  no envelope (total count, next offset) is introduced, and no default page
  size is added because a capped default would change the unparameterized
  response.
- Deterministic ordering: `ORDER BY <sort> <order>, id ASC`; the `id`
  tie-break keeps pages stable across offsets. Requests supplying none of the
  new parameters take the existing unparameterized code path, preserving
  current behavior exactly.
- The client stays a thin pass-through: unset arguments are omitted from the
  request; it adds no validation of its own.
- CLI flags: `--limit`, `--offset`, `--sort {id,title,description}`,
  `--order {asc,desc}`, `--search TEXT` (maps to `q`); the CLI enforces the
  documented bounds locally so invalid input fails before a request is sent.
- The end-to-end test needs a real server, so `uvicorn` is added to the
  execution environment; recording it in the root `pyproject.toml` is
  preferred so the requirement is declared rather than implicit.
- Open question: none.

### Documentation

Each boundary's maintained README is updated in the same change as its code:
root `README.md` states the full HTTP query contract (parameters, ranges,
defaults, ordering guarantee, 422 behavior) while keeping the statement that a
parameter-free request returns every note; `packages/notes_client/README.md`
documents the new `list_notes` arguments; `apps/notes_cli/README.md` documents
the flags with an example. No new documentation pages are created.

### Task checklist

- [ ] Execute 010 (API contract): implement, test at the HTTP boundary, update
      the root README.
- [ ] Execute 020 (client): extend `list_notes`, test request construction,
      update the client README.
- [ ] Execute 030 (CLI): add flags, add the end-to-end production-path test,
      update the CLI README.
- [ ] Run all three test suites and record results in implementation notes.

### Requirement verification

- End-to-end capability: the 030 subprocess test that starts the real service,
  seeds notes over HTTP, and runs the real `notes` command through the
  production `httpx` transport is the decisive check for the whole capability;
  it crosses CLI → client → real HTTP → service → SQLite together.
- Per-boundary evidence: 010 route tests at the ASGI/HTTP boundary, 020
  request-construction tests with a recording fake transport (component level
  only — they do not prove the network path; that is 030's job), 030 flag
  parsing tests.
- Deliberately not covered: concurrency, non-SQLite backends, large datasets,
  authentication (none exists), and consumers other than the shipped client
  and CLI.

### Additional implementation verification

- Each README example introduced by a subtask is exercised by that subtask's
  tests (the CLI example command is the shape the end-to-end run uses), so
  documented claims do not outrun tested behavior.
