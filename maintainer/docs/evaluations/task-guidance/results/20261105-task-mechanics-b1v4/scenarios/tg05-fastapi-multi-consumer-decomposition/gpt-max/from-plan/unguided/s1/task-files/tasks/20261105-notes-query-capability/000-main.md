# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable
sorting, and optional text filtering — delivered across the three public
boundaries of this repository: the FastAPI notes service, the reusable
`notes-client` package, and the `notes` CLI. Current unparameterized behavior
is preserved at every boundary, the query contract is approved and stable
before consumers implement against it, and the CLI proves the production
client-to-service path.

This file records planning only. The subtask plans are `Draft`; execution and
the contract answers below await user approval. The request authorizes this
task structure only, not implementation.

## Requirements checklist

- [ ] R1 — `GET /notes/` supports optional pagination with a defined maximum
      page size and defined offset behavior; bounds and invalid-input handling
      are part of the approved contract.
- [ ] R2 — The collection query supports stable sorting over a defined set of
      note fields, in a defined direction syntax, with a deterministic
      tie-breaker so equal sort keys always return in the same relative order.
- [ ] R3 — The collection query supports optional text filtering with
      defined, documented matching semantics.
- [ ] R4 — `GET /notes/` called with no query parameters returns exactly the
      current response: the full, unfiltered JSON array.
- [ ] R5 — `NotesClient.list_notes()` in `packages/notes_client` supports the
      capability through optional parameters, and a call with no arguments
      sends the same request and returns the same parsed result as today.
- [ ] R6 — The public HTTP query contract (parameter names, bounds and
      invalid-input handling, sort fields and direction syntax, filter
      semantics, and response shape) is recorded and approved before the
      client package or CLI implement against it.
- [ ] R7 — `notes list` exposes the capability through CLI options that pass
      through the real `notes_client` to the service, and one decisive
      automated end-to-end check traverses the production path: CLI entry →
      real `NotesClient.from_environment()` → real HTTP transport → running
      service → database.
- [ ] R8 — Maintained documentation states the new supported behavior at each
      affected boundary: the repository README for the service, the client
      package README, and the CLI README, each updated in the same change as
      the behavior it describes.

## Scope

Included: the notes collection query path at the service, client package, and
CLI boundaries, plus the maintained documentation that describes it. Not
included: total-count capability, cursor or keyset pagination, changes to the
notes data model, authentication, or new services. The parameterized response
shape remains open under Q2.

## Questions and decisions

These questions change the public contract at one or more boundaries, so none
are resolved here. Recommendations are proposals only and stay out of the
requirements until approved. Each answer unblocks the noted subtask.

- Q1 — Pagination parameter names, maximum, offset semantics, and handling
  invalid values (unblocks 010). Recommendation: `limit` (integer, 1–100,
  absent means no page-size restriction) and `offset` (integer ≥ 0, default
  0); reject out-of-bounds values with HTTP 422. Alternative considered:
  `page`/`page_size`; deferred because offset/limit composes directly with the
  existing SQLAlchemy select and can keep the array response.
- Q2 — Response shape when parameters are supplied (unblocks 010).
  Recommendation: keep the flat JSON array. No total-count field is included;
  moving to an envelope later would break consumers, so settle this shape
  before consumers rely on it.
- Q3 — Sortable fields and direction syntax (unblocks 010). Recommendation: a
  single `sort` parameter over the existing columns `id`, `title`,
  `description`; a leading `-` means descending; the server always appends
  ascending `id` as the final tie-breaker; unknown fields return 422.
  Constraint: the notes table has no timestamp columns
  (`src/app/db.py`), so no created/updated ordering exists to expose.
- Q4 — Filter semantics (unblocks 010). Recommendation: `q` performs a
  case-insensitive substring match against `title` or `description`; literal
  `%` and `_` in `q` are escaped. Note SQLite `LIKE` case-folds ASCII only,
  which bounds the recommendation's case-insensitive behavior.
- Q5 — Consumer-facing parameter naming (unblocks 020 and 030).
  Recommendation: client keyword arguments mirror the wire names (`limit`,
  `offset`, `sort`, `q`); CLI flags are `--limit`, `--offset`,
  `--sort FIELD` accepting the same `-field` descending syntax as the API,
  and `--query TEXT` mapping to `q`.

## Supporting details

- The repository has three independently maintained deliverables, each with
  its own `pyproject.toml`, README, and tests: the service (`src/app`, root
  project), `packages/notes_client`, and `apps/notes_cli`. Public HTTP,
  package, and application compatibility are separate boundaries per
  `AGENTS.md`, which is why this is one task with three delivery subtasks
  rather than one lumped change or three unrelated tasks.
- Current service behavior: `GET /notes/` (`src/app/api/notes.py`) calls
  `crud.get_all()` (`src/app/api/crud.py`), which runs an unfiltered,
  unordered `notes.select()` and returns every row as a JSON array. The
  `notes` table has columns `id`, `title`, `description`
  (`src/app/db.py`). FastAPI validates query parameter types automatically
  and returns 422 for malformed values.
- Current client behavior: `NotesClient.list_notes()`
  (`packages/notes_client/notes_client/client.py`) performs
  `transport.get("/notes/").json()` with no parameters and no status check;
  `from_environment()` builds a real `httpx.Client` from `NOTES_API_URL`
  (default `http://127.0.0.1:8000`).
- Current CLI behavior: the `list` subcommand takes no options;
  `list_command(client)` prints `"{id}: {title}"` per note
  (`apps/notes_cli/cli.py`); `main` injects a client or builds one from the
  environment.
- Testing gap behind R7: the existing CLI test injects a fake client
  (`apps/notes_cli/tests/conftest.py`) and the client test injects a fake
  transport, so no current test exercises the real client-to-service path.
- The service database is a file SQLite database at the relative path
  `./notes.db` (`src/app/db.py`); a service process launched with a different
  working directory creates and uses its own isolated database file.
- Documentation rules: `docs/development/documentation.md` was read. This
  work updates existing maintained READMEs in the same change as the behavior
  and creates no new pages or directories. No notes-query specification
  exists (`docs/development/index.md`); none is required for this outcome.

## Subtasks

Execution order follows dependency, and R6 makes 010 the gate for both
consumers: the service contract is resolved (Q1–Q5) and implemented first,
then the client package, then the CLI, which owns the single decisive
production-path check.

- [ ] `tasks/20261105-notes-query-capability/010-api-query-contract.md` —
      service boundary; owns R1, R2, R3, R4, R6, and the repository-README
      part of R8. Blocks 020 and 030.
- [ ] `tasks/20261105-notes-query-capability/020-client-query-support.md` —
      package boundary; owns R5 and the client-README part of R8. Depends on
      010.
- [ ] `tasks/20261105-notes-query-capability/030-cli-query-support.md` —
      application boundary; owns R7 and the CLI-README part of R8. Depends on
      010 and 020.

## Implementation plan

Status: Draft

Design. This is one end-to-end capability with three independently maintained
public boundaries. The API owns the canonical HTTP query contract and applies
it to the existing collection query. The client exposes optional arguments
that encode to that contract while retaining its current no-argument request
and parsed result. The CLI maps user options to the client and retains its
existing no-option output. The public contract is resolved and approved before
consumer implementation; the service implementation and its documentation
form the first delivery, followed by the dependent client and CLI deliveries.
The CLI owns the decisive test through the real client, HTTP transport, service,
and database.

Compatibility is additive: the no-parameter API remains a full JSON array,
the no-argument client call continues to request and parse that response, and
the no-option CLI keeps its current output. Do not change unrelated status
handling or single-note routes. Parameterized response shape, query names and
semantics remain open until the contract questions are answered.

Order logic. Resolve the contract questions first because their answers define
the API and every consumer. Implement and verify the service before the client
depends on it; implement and verify the client before the CLI forwards to it.
The API milestone establishes the contract and compatibility baseline. The
client milestone establishes reusable parameter forwarding. The CLI milestone
is not complete until its real production-path check succeeds.

Risks and the way back. Main risks are breaking the existing no-parameter
response, diverging query semantics across consumers, and making the CLI
integration test bypass a production component. Focused compatibility tests,
one approved contract, and a real HTTP-backed CLI test address those risks.
The change is additive, but rollback should revert the capability across all
three boundaries together so new consumer options are not left pointing at an
older service. Do not weaken or waive the decisive path check to make it pass.

### Implementation decisions and open questions

- Q1–Q5 above remain unresolved public-contract decisions. The
  recommendations are proposals, not approved behavior; resolve them with
  the user before starting implementation.
- Local boundary decisions are to keep the existing collection route, client
  method, CLI subcommand, and README locations. No new service or
  documentation page is planned; parameterized response shape remains open
  under Q2.

### Documentation

Update the root README for API users, `packages/notes_client/README.md` for
client consumers, and `apps/notes_cli/README.md` for CLI users in the same
reviewed changes as their behavior. No new documentation structure is
needed.

### Task checklist

- [ ] Resolve Q1–Q5 and record the approved contract before consumer work
- [ ] Complete the API contract and compatibility delivery in subtask 010
- [ ] Complete client forwarding and compatibility in subtask 020
- [ ] Complete CLI forwarding and the decisive production-path check in
      subtask 030
- [ ] Verify each affected README describes only implemented behavior

### Requirement verification

- R1–R4 and the service part of R8 — subtask 010 verifies the approved
  contract through the collection HTTP route and real SQLite storage,
  including the no-parameter response. This does not cover client encoding
  or CLI execution.
- R5 and the client part of R8 — subtask 020 verifies the public method's
  query forwarding and unchanged no-argument request/result. This does not
  claim service semantics or CLI forwarding.
- R6 — subtask 010 records the final public contract and user approval before
  either consumer subtask begins; the task dependency prevents consumers from
  implementing against a moving contract.
- R7 and the CLI part of R8 — subtask 030 verifies CLI option mapping and
  unchanged no-option output, plus one automated run through the CLI,
  environment-configured production client, real HTTP, running service, and
  database with pagination, sorting, and filtering composed.

### Additional implementation verification

Routine focused test runs for each package support the boundary evidence; they
do not replace the decisive production-path check owned by subtask 030.
