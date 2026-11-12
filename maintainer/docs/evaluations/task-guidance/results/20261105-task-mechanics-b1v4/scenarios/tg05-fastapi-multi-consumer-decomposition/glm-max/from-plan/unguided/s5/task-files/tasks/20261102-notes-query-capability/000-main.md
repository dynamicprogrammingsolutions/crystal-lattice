# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable sorting,
and optional text filtering — to the notes service HTTP API, the reusable
`notes-client` package, and the `notes` CLI, while preserving today's
unparameterized behavior at every boundary.

## Requirements checklist

- [ ] R1. `GET /notes/` accepts optional query parameters for bounded
      pagination, stable sorting, and text filtering, according to a public
      contract approved before client or CLI query support is implemented.
- [ ] R2. Unparameterized `GET /notes/` keeps its current behavior: HTTP 200
      with a JSON array of all notes and the existing note object shape.
- [ ] R3. The parameterized public HTTP contract is approved and recorded as
      decided in this file before `notes-client` or `notes-cli` gain query
      support. Any contract change is returned to the user for approval
      before consumer work proceeds.
- [ ] R4. `NotesClient.list_notes()` accepts optional pagination, sorting, and
      filtering arguments that forward to the service; a no-argument call is
      wire-identical to today's behavior (same request path, no query string,
      parsed JSON list result).
- [ ] R5. `notes list` accepts corresponding options and produces its output
      through the production `NotesClient` → HTTP service path.
- [ ] R6. One automated check traverses the real production path — CLI
      invocation → `NotesClient` → real HTTP transport → running FastAPI
      service → SQLite — exercising pagination, sorting, and filtering
      together in a single scenario.
Requirement ownership: R1–R3 →
`tasks/20261102-notes-query-capability/010-api-query-contract.md`; R4 →
`tasks/20261102-notes-query-capability/020-client-query-parameters.md`;
R5–R6 →
`tasks/20261102-notes-query-capability/030-cli-query-options.md`.

## Subtasks

- [ ] `tasks/20261102-notes-query-capability/010-api-query-contract.md`
- [ ] `tasks/20261102-notes-query-capability/020-client-query-parameters.md`
- [ ] `tasks/20261102-notes-query-capability/030-cli-query-options.md`

## Questions and decisions

The following contract questions are unresolved. Their answers affect public
interfaces; do not resolve them in implementation without user approval.
Update affected child plans after approval.

- Q1 — Parameterized response shape and whether pagination metadata is
  exposed.
- Q2 — Pagination parameter names, defaults, bounds, and invalid-value
  behavior.
- Q3 — Supported sort keys, direction syntax, default ordering, and
  deterministic tie-break behavior.
- Q4 — Text-filter matching semantics: fields, matching mode, and
  case-sensitivity.
- Q5 — CLI option names and their mapping to the approved API/client
  contract.
- D1 — Structure decision: the work is split into three boundary-owned
  subtasks because the HTTP API, Python client package, and CLI application
  have separate public compatibility surfaces (per repository `AGENTS.md`).
  Testing, documentation, and integration work stay inside each child.

## Supporting details

- Service today: the collection route (`src/app/api/notes.py:8-10`) returns
  `crud.get_all()` (`src/app/api/crud.py:3-4`), a full `notes.select()` fetch.
  No pagination, sorting, or filtering exists anywhere in the service.
- Schema fact (`src/app/db.py`): `notes(id INTEGER primary key,
  title VARCHAR(50), description VARCHAR(50))`. No timestamps, so the sort
  allowlist can only contain real columns.
- Stack fact: FastAPI + `databases` + SQLAlchemy core + SQLite (root
  `pyproject.toml`); these support validated HTTP query inputs and database
  filtering, ordering, and limiting.
- Client today: `NotesClient` wraps any transport exposing
  `.get(path, **kwargs)` and `list_notes()` calls `self.transport.get("/notes/")`
  with no parameters (`packages/notes_client/notes_client/client.py:22`).
  The package has its own `pyproject.toml`, README, and tests.
- CLI today: `notes list` prints `{id}: {title}` per note
  (`apps/notes_cli/cli.py:7-9`); `NOTES_API_URL` selects the service
  (default `http://127.0.0.1:8000`). Its tests inject a stub client, which
  cannot prove the production path — hence R6. The CLI also has packaging
  defects and a failing baseline test, recorded in 030, which owns that
  boundary.
- Test harness facts: service tests run `TestClient` against the real app and
  real SQLite (`src/tests/conftest.py`); client tests use a hand-rolled
  transport stub; CLI tests use a stub client. No live-server harness exists;
  `uvicorn` is not currently a dependency anywhere.
- Environment baseline (verified): `pytest` 9.1.1 and `httpx` are installed;
  `fastapi`, `databases`, `sqlalchemy`, and `uvicorn` are not, so the service
  suite cannot run until its dependencies are installed. Suite baselines:
  client 1 passed; CLI 1 failed (`tests/test_cli.py` raises `NameError` —
  see 030); service suite not runnable in this environment.
- `docs/development/index.md` states that no notes-query specification
  exists. This task directory tracks the requested capability.
- Constraint from the original request: the public contract must be stable
  before consumers rely on it, and the CLI must prove the production
  client-to-service path. These became R3 and R5–R6.

## Implementation plan

Status: Draft

### Approach

The capability is one contract expressed at three independently owned
boundaries, so the plan is a contract-freeze followed by two consumer
deliverables in dependency order:

1. `tasks/20261102-notes-query-capability/010-api-query-contract.md`
   records the approved public contract before implementing it at the HTTP
   boundary, preserving R2, and updates service documentation in the same
   change.
2. `tasks/20261102-notes-query-capability/020-client-query-parameters.md`
   adds optional arguments to `NotesClient.list_notes()` and forwards them
   according to the approved contract. It starts only after
   `tasks/20261102-notes-query-capability/010-api-query-contract.md`
   completes (R3).
3. `tasks/20261102-notes-query-capability/030-cli-query-options.md` adds
   corresponding `notes list` options and owns the decisive end-to-end check
   (R6) through the real CLI, client, transport, and service.

Component responsibilities: the service owns query semantics and validation;
the client owns request construction (encoding parameters, omitting absent
ones); the CLI owns argument parsing and presentation only. Each boundary
stays thin at its edge — the CLI does not re-validate what the service
validates.

Compatibility states: HTTP, client, and CLI additions preserve existing
unparameterized behavior. The capability is read-only and no persisted-data
change is currently indicated. The way back at each milestone is reverting
that boundary's change.

Order logic:
`tasks/20261102-notes-query-capability/010-api-query-contract.md` must
complete first because the client and CLI children publish consumer
interfaces that would be broken by later contract changes (R3). Each
milestone leaves its focused suite green, so work can stop safely after any
child.

### Verification strategy

Each child names its own decisive evidence at its own boundary: the API child
uses tests through the real app and database, the client child uses
request-construction tests through real `httpx` machinery, and the CLI child
uses the live CLI → client → HTTP → service scenario. Parent-level evidence
is all three suites exiting cleanly plus the CLI child's end-to-end scenario
passing; see "Requirement verification" below.

### Risks and the way back

- Contract drift after consumers build: mitigated by R3 gating and by the API
  child returning deviations to the user before client or CLI work starts.
- Pagination defaults silently changing unparameterized behavior: contract
  approval must resolve defaults, and the API tests pin R2.
- Stubby test harnesses hiding product defects: the client and CLI stubs
  cannot prove the production path, so the live check in the CLI child is
  decisive and may not be skipped or replaced with a mock (per the task
  rules).
- The CLI child needs `uvicorn` as a test/development dependency and must
  isolate the SQLite file per test.
- Rollback: each child is scoped to one boundary and can be reverted without
  changing persisted data; no migration is planned.

### Implementation decisions and open questions

- Q1–Q5 must be answered and approved before consumer surfaces are defined;
  approval of this Draft alone does not resolve them.
- Client argument names and CLI option names follow the approved contract
  and must be recorded before implementation.
- Package versioning policy is not established by this task and remains out
  of scope unless repository release practice requires a change.

### Documentation

- Root `README.md` (service audience) — updated with the API child; its
  current claim that the collection route "returns every note as a JSON
  array" stays true for the unparameterized call and gains the documented
  parameters.
- `packages/notes_client/README.md` — updated with the client child.
- `apps/notes_cli/README.md` — updated with the CLI child.
- No new documentation pages or directories: the smallest structure that
  helps the reader is the three existing per-boundary READMEs, per
  `docs/development/documentation.md`.

### Task checklist

- [ ] Resolve and record Q1–Q5 with user approval before execution.
- [ ] Complete
      `tasks/20261102-notes-query-capability/010-api-query-contract.md`.
- [ ] Complete
      `tasks/20261102-notes-query-capability/020-client-query-parameters.md`.
- [ ] Complete
      `tasks/20261102-notes-query-capability/030-cli-query-options.md`.
- [ ] Run all three packages' test suites and confirm clean collection and
      exit; record the results in Implementation notes.
- [ ] Append the completion entry to this file (outcome, requirement
      evidence, verification performed or blocked, deviations, deferred
      scope).

### Requirement verification

- R1, R2 → the API child's tests through the real app + SQLite (service
  boundary).
- R3 → the API child's completion entry stating the implemented contract
  matches the decided contract in this file, dated before the client child
  starts.
- R4 → the client child's request-construction tests through real httpx
  machinery.
- R5, R6 → the CLI child's single live end-to-end scenario through real
  server, transport, client, and CLI code.
- Deliberately not covered at this level: the setuptools console-script shim
  (packaging, not product logic), and performance/behavior under concurrent
  load (out of scope).
