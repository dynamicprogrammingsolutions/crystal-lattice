# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable
sorting, and optional text filtering — delivered across the three public
boundaries of this repository: the FastAPI notes service, the reusable
`notes-client` package, and the `notes` CLI. Current unparameterized behavior
is preserved at every boundary, the query contract is approved and stable
before consumers implement against it, and the CLI proves the production
client-to-service path.

This file records planning only. The subtask plans are `Draft`; execution and
the contract answers below await user approval. Creating this task structure
does not authorize implementation.

## Requirements checklist

- [ ] R1 — `GET /notes/` supports optional, bounded pagination: a page-size
      parameter with an enforced maximum and a start-offset parameter with an
      enforced minimum; out-of-bounds requests are rejected as errors rather
      than returning partial or unbounded results.
- [ ] R2 — The collection query supports stable sorting over a defined set of
      note fields, in a defined direction syntax, with a deterministic
      tie-breaker so equal sort keys always return in the same relative order.
- [ ] R3 — The collection query supports optional text filtering with
      defined, documented matching semantics.
- [ ] R4 — `GET /notes/` called with no query parameters returns exactly
      today's response: the full, unfiltered JSON array.
- [ ] R5 — `NotesClient.list_notes()` in `packages/notes_client` supports the
      capability through optional parameters, and a call with no arguments
      sends the same request and returns the same result as today.
- [ ] R6 — The public HTTP query contract (parameter names, bounds, sort
      fields and direction syntax, filter semantics, response shape) is
      recorded and approved before the client package or CLI implement
      against it.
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
included: single-note routes, response envelopes or total counts, cursor or
keyset pagination, changes to the notes data model, authentication, or new
services.

## Questions and decisions

These questions change the public contract at one or more boundaries, so none
are resolved here. Recommendations are proposals only and stay out of the
requirements until approved. Each answer unblocks the noted subtask.

- Q1 — Pagination parameters and bounds (unblocks 010). Recommendation:
  `limit` (integer, 1–100, absent means no paging) and `offset` (integer ≥ 0,
  default 0); out-of-bounds values return HTTP 422. Alternative considered:
  `page`/`page_size`; deferred because offset/limit composes directly with the
  existing SQLAlchemy select and keeps the array response.
- Q2 — Response shape when parameters are supplied (unblocks 010).
  Recommendation: keep the flat JSON array. Tradeoff: no total-count field is
  available; moving to an envelope later would break consumers, so this also
  decides whether a count can ever be added without a new opt-in mechanism.
- Q3 — Sortable fields and direction syntax (unblocks 010). Recommendation: a
  single `sort` parameter over the existing columns `id`, `title`,
  `description`; a leading `-` means descending; the server always appends
  ascending `id` as the final tie-breaker; unknown fields return 422.
  Constraint: the notes table has no timestamp columns
  (`src/app/db.py`), so no created/updated ordering exists to expose.
- Q4 — Filter semantics (unblocks 010). Recommendation: `q` performs a
  case-insensitive substring match against `title` or `description`; literal
  `%` and `_` in `q` are escaped. Note SQLite `LIKE` case-folds ASCII only.
- Q5 — Consumer-facing parameter naming (unblocks 020 and 030).
  Recommendation: client keyword arguments mirror the wire names (`limit`,
  `offset`, `sort`, `q`); CLI flags are `--limit`, `--offset`,
  `--sort FIELD` accepting the same `-field` descending syntax as the API,
  and `--query TEXT` mapping to `q`.
- Q6 — Client status handling (unblocks 020). Recommendation:
  `list_notes()` calls `raise_for_status()` before parsing JSON. This changes
  error behavior only — a non-2xx body currently parses silently — but it
  touches the shared method, so it is flagged for approval rather than folded
  in silently.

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
- No `tasks/` directory existed before this one; this is the first task
  structure in the repository.

## Subtasks

Execution order follows dependency, and R6 makes 010 the gate for both
consumers: the service contract is resolved (Q1–Q4) and implemented first,
then the client package, then the CLI, which owns the single decisive
production-path check.

- [ ] `tasks/20261105-notes-query-capability/010-api-query-contract.md` —
      service boundary; owns R1, R2, R3, R4, and the repository-README part
      of R8. Blocks 020 and 030.
- [ ] `tasks/20261105-notes-query-capability/020-client-query-support.md` —
      package boundary; owns R5 and the client-README part of R8. Depends on
      010.
- [ ] `tasks/20261105-notes-query-capability/030-cli-query-support.md` —
      application boundary; owns R7 and the CLI-README part of R8. Depends on
      010 and 020.
