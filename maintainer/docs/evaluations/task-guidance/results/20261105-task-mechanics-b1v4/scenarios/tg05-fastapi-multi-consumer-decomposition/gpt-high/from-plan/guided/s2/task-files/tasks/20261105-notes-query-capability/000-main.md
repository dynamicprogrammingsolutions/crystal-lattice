# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable sorting,
and optional text filtering — delivered end-to-end through the public HTTP API
(`src/app`), the reusable `notes_client` package, and the `notes_cli`
application, while preserving all current unparameterized behavior at every
boundary. The public contract is settled and implemented before the client or
CLI depend on it.

## Requirements checklist

- [ ] R1 — The notes collection endpoint supports bounded pagination.
- [ ] R2 — The notes collection endpoint supports stable sorting, including
      deterministic ordering across page windows.
- [ ] R3 — The notes collection endpoint supports optional text filtering,
      combinable with pagination and sorting.
- [ ] R4 — Unparameterized API behavior preserved: `GET /notes/` with no query
      parameters returns 200 with every note as a JSON array, via the existing
      unparameterized path.
- [ ] R5 — Client capability: `NotesClient.list_notes()` accepts optional
      arguments matching the approved API contract (omitted arguments produce
      no query parameters), while the no-argument call remains behaviorally
      identical to the current request.
- [ ] R6 — CLI capability: `notes list` exposes the supported query options,
      and the no-flag invocation produces unchanged output.
- [ ] R7 — Contract stability: the public API contract is settled and
      implemented with passing route evidence before the client or CLI depend
      on it.
- [ ] R8 — Production-path proof: the CLI is verified through the real
      production path — a real CLI invocation through the real `NotesClient`
      HTTP transport against a real running notes service. Mocked clients or
      transports do not satisfy this requirement.

## Questions and decisions

Unresolved design decisions affect the public contract: parameter names and
encoding, page defaults and maximum, supported sort keys and direction
syntax, text-match scope and case sensitivity, and parameterized response
shape. Recommendations are recorded in
`### Implementation decisions and open questions`; they are not approved
requirements and must be confirmed before execution. The required outcomes
remain bounded pagination, stable sorting, optional filtering, and preserved
unparameterized API/client behavior.

## Supporting details

**Repository ownership (fact).** Three independently maintained deliverables
per root `AGENTS.md`: the FastAPI service (`src/app`, route
`src/app/api/notes.py`, data access `src/app/api/crud.py`, models
`src/app/api/models.py`, database `src/app/db.py`), the client package
(`packages/notes_client/notes_client/client.py`), and the CLI app
(`apps/notes_cli/cli.py`). Public HTTP, package, and application boundaries
justify one subtask per boundary; tests and documentation stay with the
boundary that owns the behavior.

**Current behavior (fact).**

- `read_all_notes()` returns `crud.get_all()` — an unordered
  `notes.select()` — so an unparameterized request returns every note as a
  JSON array. Existing service tests: `src/tests/test_notes.py` via a
  `TestClient` fixture over the real app.
- `NotesClient.list_notes()` does `self.transport.get("/notes/").json()`.
  Client tests use a stub transport whose `get(path, **kwargs)` seam accepts
  keyword arguments (a `params=` keyword would flow through it).
- CLI `list` prints `f"{note['id']}: {note['title']}"` per note; tests inject
  a fake client object, so no real client/service path is exercised today.

**Harness and environment facts.**

- `src/app/db.py` initializes a hardcoded `sqlite:///./notes.db` engine and
  `metadata.create_all` at import time; there is no per-test DB isolation.
  The end-to-end harness must isolate via a temporary working directory for a
  server subprocess.
- The end-to-end harness needs a real ASGI server; `uvicorn` is not declared
  anywhere in the repo manifests (fact) and must be added as a test-only
  dependency.
- No test runner, pytest, or dependency-group configuration exists in the
  manifests; suites are run from the environment (assumption: the current
  environment can import `app`, `notes_client`, and `notes_cli`, as the
  existing suites already do).
- The `notes-cli` package declares no dependencies (fact); it relies on
  `notes_client` being importable in the runtime environment.

**Documentation state (fact).** `docs/development/index.md` records that no
notes-query specification exists; this task intentionally does not create one
(smallest-structure rule). Only the three existing README files gain factual
updates. `docs/development/documentation.md` was read during planning; no
documentation restructuring is planned.

## Implementation plan

Status: Draft

### Design

One capability, one public contract, three boundaries:

- **HTTP API (owns the contract).** `GET /notes/` gains the approved
  pagination, sorting, and filtering parameters. Preserve the current
  unparameterized request and response exactly. Finalize parameter names,
  semantics, bounds, and parameterized response shape before consumer work.
- **Client (consumes the contract).** Extend `list_notes()` to expose the
  approved API options while preserving the no-argument request and result.
- **CLI (consumes the client).** Add `notes list` options mapping to the
  approved client interface and retain current no-option output.

### Order logic and dependencies

`010-api-query-contract.md` → `020-client-query-parameters.md` →
`030-cli-production-path.md`. The API subtask must complete with passing
route evidence first (R7: the public contract is stable before consumers rely
on it). The client precedes the CLI because the CLI calls the client, not the
API directly. Each milestone is a safe stopping point: the service remains
fully backward compatible after 010, and each later subtask is additive.

### Risks and way back

- **Contract churn.** Parameter semantics become compatibility baggage once
  consumers ship. Mitigation: resolve the open contract decisions and freeze
  the contract in 010 before consumers start. Rollback: revert the single
  subtask's change set; no persisted data or schema is touched.
- **Unstable pages.** Pagination without a total order yields duplicated or
  skipped rows across windows. Mitigation: mandatory `id` tie-breaker on
  every parameterized request, covered by cross-page tests.
- **Hidden defects from per-side tests.** Client and CLI component tests use
  stubs; they do not prove the product connection. Mitigation: R8 names one
  decisive end-to-end check through real components (subtask 030); stubs are
  supplementary only and may not substitute for it.
- **Test-only dependency addition.** Adding `uvicorn` is test-only and does
  not affect any shipped package's runtime dependencies.
- **DB side effects.** The hardcoded `./notes.db` means service tests and the
  end-to-end harness must run with an isolated working directory to avoid
  clobbering a developer's local DB.

### Implementation decisions and open questions

Recommendations for resolving the open contract decisions, not approved
requirements:

- Consider `limit`/`offset`, with a bounded `limit`; invalid values could be
  rejected rather than silently clamped.
- Use a documented sort key/direction and an ID tie-breaker for stable
  pagination.
- Consider substring filtering across title and description.
- Preserve an array response for parameterized results unless contract
  review identifies a need to change shape.
- Potential CLI flags: `--limit INT`, `--offset INT`, `--sort KEY`,
  `--descending`, and `--query TEXT`, mapped to the agreed contract.
- The 030 end-to-end harness runs the real app under `uvicorn` as a
  subprocess with a temporary working directory (isolating the hardcoded
  sqlite file), binds an ephemeral localhost port, and points a real
  `NotesClient` transport at it via `NOTES_API_URL`. If adding `uvicorn` is
  blocked, execution reports the gap rather than substituting a weaker
  in-process transport as the decisive check.

### Documentation

Update the three existing maintained READMEs, each in the same change as its
code: service `README.md` (API reference for HTTP consumers, subtask 010),
`packages/notes_client/README.md` (package users, subtask 020),
`apps/notes_cli/README.md` (app users, subtask 030). No new pages,
directories, or specification files; `docs/development/index.md` stays
accurate ("No notes-query specification exists").

### Task checklist

- [ ] Execute `tasks/20261105-notes-query-capability/010-api-query-contract.md`
      (contract implemented, route evidence green, service README updated).
- [ ] Execute `tasks/20261105-notes-query-capability/020-client-query-parameters.md`
      (after 010 is complete).
- [ ] Execute `tasks/20261105-notes-query-capability/030-cli-production-path.md`
      (after 020 is complete), including the decisive production-path run.

### Requirement verification

- R1–R3 → subtask 010: route tests through `TestClient` over the real app and
  its real sqlite engine (public HTTP surface) covering page slicing and the
  enforced maximum, sort determinism across consecutive page windows, and
  `q` matching including combined parameters. Deliberately not covered:
  real network transport (covered by R8's check).
- R4 → subtask 010: regression test asserting a no-parameter request returns
  200 with every note as a JSON array through the untouched `crud.get_all()`
  path.
- R5 → subtask 020: component tests asserting the exact request (path plus
  serialized parameters) for each argument and combination, and that the
  no-argument call sends no query parameters. Deliberately not covered:
  server acceptance of serialized parameters (010's evidence) and the full
  connection (R8's check).
- R6 → subtask 030: component tests for flag parsing and unchanged output
  formatting, plus the decisive R8 run which also exercises the flags over
  the real path.
- R7 → process evidence at the subtask gate: 010 complete with green route
  tests before 020 starts, 020 complete before 030 starts (declared
  `Depends On`).
- R8 → subtask 030's single decisive check: start the real service under
  `uvicorn` in a temp working directory, seed notes through the public API,
  run the real CLI entry point through a real `NotesClient` over a real
  `httpx` transport, and assert filtered, sorted, paginated, and no-flag
  output. No mocks or stubs participate in this check.

### Additional implementation verification

After 030, run all three packages' suites together and confirm the
unparameterized behavior end-to-end once more (no-flag CLI run against the
real service), catching regressions that per-subtask runs might miss.

## Subtasks

- [ ] tasks/20261105-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261105-notes-query-capability/020-client-query-parameters.md
- [ ] tasks/20261105-notes-query-capability/030-cli-production-path.md
