# One supported notes-query capability across API, client, and CLI

Add a single supported notes-query capability — bounded pagination, stable
sorting, and optional text filtering — consistently across the public HTTP
API, the reusable `notes-client` package, and the `notes` CLI, while
preserving current unparameterized API and client behavior and proving the
production client-to-service path from the CLI.

## Requirements checklist

- [ ] R1. One notes-query capability (bounded pagination, stable sorting,
      optional text filtering) is available at all three boundaries under one
      agreed public contract. Owner: contract defined by
      `010-api-query-contract.md`; delivered through the combination of 010,
      020, and 030; confirmed end to end by R8.
- [ ] R2. `GET /notes/` supports bounded pagination with an enforced maximum
      page size, stable sorting with a defined default order and
      deterministic tie-breaker, and optional text filtering. Owner:
      `010-api-query-contract.md`.
- [ ] R3. Unparameterized `GET /notes/` preserves current behavior: the
      complete collection as a JSON array with the existing response shape.
      Owner: `010-api-query-contract.md`.
- [ ] R4. `NotesClient` exposes the capability as optional arguments and
      forwards them to the service per the public contract. Owner:
      `020-client-query-support.md`.
- [ ] R5. `NotesClient.list_notes()` with no arguments preserves current
      behavior and result shape. Owner: `020-client-query-support.md`.
- [ ] R6. `notes list` supports the capability through options, and a bare
      `notes list` preserves current output behavior. Owner:
      `030-cli-production-path.md`.
- [ ] R7. The public contract (parameter names, semantics, bounds, defaults)
      is defined and documented before the client or CLI ships behavior that
      depends on it. Owner: `010-api-query-contract.md`; gates 020 and 030.
- [ ] R8. A decisive check runs the real CLI through the production client
      path (`NotesClient.from_environment()` against a real running service)
      and verifies query results end to end. Owner:
      `030-cli-production-path.md`.
- [ ] R9. Each maintained boundary document — root `README.md` for the API,
      `packages/notes_client/README.md`, and `apps/notes_cli/README.md` —
      describes the new behavior in the same reviewed change that makes it
      true. Owners: API portion in 010, client portion in 020, CLI portion in
      030.

## Subtasks

- [ ] tasks/20261029-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261029-notes-query-capability/020-client-query-support.md
- [ ] tasks/20261029-notes-query-capability/030-cli-production-path.md

Execution order 010 → 020 → 030. The ordering is enforced by the `Depends On:`
declarations in each subtask file; filename numbering is not itself the
dependency.

## Open requirement questions

Requirement questions: the answers change required outcomes or constraints.
None are resolved by this task file; resolve each with the user before the
affected subtask is implemented.

- RQ1. Pagination: parameter names, semantics, defaults, and the enforced
  maximum page size. (Affects 010.)
- RQ2. Invalid pagination values: how malformed values and values above the
  maximum page size are handled (for example, rejected or capped).
  (Affects 010.)
- RQ3. Sorting: supported fields, allowed directions, default order, and the
  stable tie-breaker. (Affects 010.)
- RQ4. Filtering: which text fields (title and/or description) and which
  matching semantics. (Affects 010.)
- RQ5. Compatibility nuance: does the stable default ordering also apply to
  unparameterized `GET /notes/` requests — whose order is currently
  unspecified database order — or does the unparameterized path keep its
  exact current form unless sort parameters are present? (Affects R3 and
  010.)

Recommendation (recorded as a recommendation, not a decision): page-size plus
offset pagination with an explicit small maximum; ascending `id` as the
default order and `id` as the tie-breaker; case-insensitive substring
filtering over both `title` and `description`; apply the stable default order
in all cases and document it, since prior ordering was never contractual.

## Supporting details

Facts from repository inspection (2026-10-29):

- API: `src/app/api/notes.py` route `GET /notes/` calls `crud.get_all()`
  (`src/app/api/crud.py`), an unordered `notes.select()` that returns every
  row. Schema (`src/app/db.py`): `id` (integer primary key), `title`,
  `description` (both `varchar(50)`); SQLite file database `notes.db` is
  created at import time. API tests use `fastapi.testclient.TestClient(app)`
  (`src/tests/conftest.py`).
- Client: `packages/notes_client/notes_client/client.py` `list_notes()` calls
  `self.transport.get("/notes/")` with no parameters and returns `.json()`.
  `NotesClient.from_environment()` builds an `httpx.Client` from the
  `NOTES_API_URL` environment variable (default `http://127.0.0.1:8000`).
  The test fake transport accepts `**kwargs`, so forwarded query parameters
  are assertable at the client boundary; that evidence is component-level
  only and does not prove the HTTP contract.
- CLI: `apps/notes_cli/cli.py` has a single `list` subparser;
  `list_command` prints `f"{note['id']}: {note['title']}"`. The test fixture
  injects a fake client, so current CLI tests do not traverse the production
  client-to-service path. Console script: `notes = notes_cli.cli:main`.
- The client and CLI are independently maintained packages. Per `AGENTS.md`,
  public HTTP, package, and application compatibility boundaries can justify
  separate deliverables, which is why this is three capability subtasks
  rather than one implementation task.
- Documentation: root `README.md` documents API behavior ("The collection
  route currently returns every note as a JSON array.");
  `docs/development/index.md` states "No notes-query specification exists."
  Smallest-structure guidance favors updating the existing boundary READMEs
  over creating a specification page.
- Failed approaches: none recorded; this is the initial plan.

## Execution plan

Status: Draft

Approach: contract-first, then consumers in dependency order. The public
query contract is settled with the user (RQ1–RQ5), implemented and documented
at the HTTP boundary (010), mirrored by the client as a thin forwarder (020),
and exposed by the CLI with a decisive production-path check (030).

Design:

- Component responsibilities. The API owns the contract and its semantics:
  parameter validation, bounds, ordering, filtering, and pagination are
  implemented once in `src/app/api/notes.py` and `src/app/api/crud.py`.
  `NotesClient` mirrors the contract parameter names as optional method
  arguments and forwards them as HTTP query parameters; it holds no query
  logic of its own. The CLI adapts argv options to client arguments and
  renders output; it holds no query logic either. The API documentation is
  the single source of truth for the contract.
- Interfaces and data flow. `notes list [options]` → `NotesClient.list_notes(...)`
  → `GET /notes/?<contract params>` → SQLAlchemy select with optional filter
  predicate, deterministic `ORDER BY` (sort field plus `id` tie-breaker), and
  `LIMIT`/`OFFSET` within the enforced maximum → JSON array response → client
  returns decoded JSON → CLI prints `id: title` lines.
- Compatibility and dependency states. Unparameterized `GET /notes/` keeps
  returning the complete collection as a JSON array (ordering per the RQ4
  resolution). Zero-argument `list_notes()` keeps issuing the exact current
  request. Bare `notes list` keeps current output behavior. 010 must be
  complete — contract implemented and documented — before 020 starts, and
  020 before 030.
- Material decisions. RQ1–RQ5 are unresolved and material (public contract);
  they require user agreement before 010 implementation. No other material
  decisions are anticipated; local, reversible implementation choices are
  left to each subtask.
- Verification strategy. Each boundary gets focused evidence at its own
  public boundary, plus one decisive end-to-end check owned by 030 that
  traverses the real CLI, the production environment-based client, a real
  running service, and the real database in a single run. Per-side tests
  (API route tests, mock-transport client tests, injected-client CLI tests)
  do not substitute for that decisive check.

### Implementation decisions and open questions

- Open requirement questions RQ1–RQ5 (see above) must be resolved with the
  user before 010 implementation; the recorded recommendation is a starting
  point, not a decision. Answers may adjust the requirement wording in this
  file and in the subtasks before execution proceeds.
- No fallback or error behavior beyond what the resolved contract specifies
  will be invented.

### Documentation

- Root `README.md`: replace the "currently returns every note" description
  with the supported query contract (parameters, bounds, defaults,
  compatibility), including any `Not implemented` markers only if drafting
  ahead of execution.
- `packages/notes_client/README.md`: document the new optional method
  arguments and the preserved zero-argument behavior.
- `apps/notes_cli/README.md`: document the new `notes list` options and the
  preserved bare-command behavior.
- `docs/development/index.md` is reconciled only if its "No notes-query
  specification exists" sentence becomes false; no new documentation
  structure is created.

### Task checklist

- [ ] Execute `tasks/20261029-notes-query-capability/010-api-query-contract.md`
      (after RQ1–RQ5 are resolved).
- [ ] Execute `tasks/20261029-notes-query-capability/020-client-query-support.md`.
- [ ] Execute `tasks/20261029-notes-query-capability/030-cli-production-path.md`.

### Requirement verification

- R2, R3, R7 → `TestClient` integration tests against the real app and
  SQLite database, covering pagination subsets and bound enforcement, stable
  ordering and tie-breaking, filter matches and exclusions, and the
  unparameterized regression; contract documentation lands
  in the same change. (010.)
- R4, R5 → client component tests through the fake transport asserting the
  forwarded query parameters and the unchanged zero-argument request. (020.)
- R6 → CLI component tests with an injected client asserting option-to-
  argument mapping and unchanged bare-command behavior. (030.)
- R8 → decisive production-path integration check: real server, real
  environment-based client, real CLI invocation. (030.)
- R1 → confirmed by the R8 run, which exercises the one capability across
  all three boundaries through real components.
- R9 → the three documentation updates reviewed in the same changes as the
  behavior they describe.

### Additional implementation verification

- After 030, run all three test suites (`src/tests`,
  `packages/notes_client/tests`, `apps/notes_cli/tests`) and confirm clean
  collection and exit.
- Confirm no incidental workspace side effects (for example a stray
  `notes.db` from importing `app.db`) remain.
