# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable
sorting, and optional text filtering — to the public notes API, the reusable
`notes-client` package, and the `notes-cli` application, preserving all
current unparameterized behavior. The public contract is decided and
approved; implementation has not started and the plans below are `Draft`.

## Requirements checklist

- [ ] The notes collection capability supports bounded pagination, stable
  sorting, and optional text filtering through one documented query contract
  on `GET /notes/`, expressed equivalently at the API, client, and CLI
  boundaries.
- [ ] Unparameterized API requests keep today's behavior: every note returned
  as a JSON array with unchanged response shape and ordering semantics.
- [ ] `NotesClient.list_notes()` called with no arguments sends the same
  request and returns the same value as it does today.
- [ ] The public query contract is fixed and implemented in the API before
  the client or CLI adopt it; no consumer work depends on parameters the API
  has not already stabilized.
- [ ] The CLI exposes the supported query options, and one decisive check
  traverses the production path together — real CLI invocation through the
  production `NotesClient` transport against the real running service —
  observing pagination, sorting, and filtering in the output.
- [ ] Each affected maintained README (service, client, CLI) documents the
  supported query behavior in the same change that makes it true.

## Questions and decisions

- The query contract details (parameter names, bounds, defaults, sort keys,
  text-match semantics) were presented as a recommendation with the original
  plan, and the user approved proceeding with that plan; they are recorded as
  decisions in the implementation plan below. No requirement questions
  remain unresolved.
- Decision: the response stays a bare JSON array. No envelope or metadata is
  added, so existing consumers keep parsing the collection as a list.
- Decision: zero-parameter requests keep today's unparameterized code path
  and ordering semantics. The contract's defaults — including default
  ordering — apply only when at least one query parameter is supplied.

## Supporting details

Repository facts investigated on 2026-11-05:

- Service (`src/app`): the FastAPI app in `src/app/main.py` mounts the notes
  router at `/notes`; `GET /notes/` (`src/app/api/notes.py`) returns
  `crud.get_all()` (`src/app/api/crud.py`) — an unparameterized
  `notes.select()` fetch returning every row. The SQLite `notes` table
  (`src/app/db.py`) has columns `id`, `title` (String 50), `description`
  (String 50). There are no timestamp columns, so sort keys are limited to
  stored columns.
- Service tests (`src/tests/conftest.py`) run the real app in-process through
  FastAPI `TestClient`; current coverage only asserts a 200 list and a 201
  create.
- Client (`packages/notes_client`): `NotesClient` wraps an injected
  transport; `from_environment()` builds a real `httpx.Client` from
  `NOTES_API_URL` (default `http://127.0.0.1:8000`); `list_notes()` GETs
  `/notes/` and returns `.json()`. Package dependencies: `httpx` only. Client
  tests use a fake transport whose `get(path, **kwargs)` returns `[]` and
  captures nothing.
- CLI (`apps/notes_cli`): an argparse `list` subcommand;
  `list_command(client)` prints `f"{note['id']}: {note['title']}"` per note;
  `main(argv, client)` uses the injected client or
  `NotesClient.from_environment()`. Console script:
  `notes = notes_cli.cli:main`. `cli.py` has no `__main__` guard. CLI tests
  inject a fake client whose `list_notes()` takes no arguments.
- No package declares `uvicorn`; the service has so far only been exercised
  in-process. The decisive end-to-end check therefore needs `uvicorn` added
  as a test dependency of `notes-cli` (decided in subtask 030).
- `docs/development/index.md` records that no notes-query specification
  exists. Root `README.md`, `packages/notes_client/README.md`, and
  `apps/notes_cli/README.md` describe today's unparameterized behavior and
  are the maintained documentation to update in place.
- Per root `AGENTS.md`, the service, client package, and CLI application are
  independently maintained; public HTTP, package, and application
  compatibility boundaries justify separate deliverables — hence three
  subtasks with explicit dependencies rather than one file or test-level
  splits.

## Subtasks

- [ ] tasks/20261105-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261105-notes-query-capability/020-client-query-support.md
- [ ] tasks/20261105-notes-query-capability/030-cli-query-and-production-path.md

## Implementation plan

Status: Draft

### Design

Public contract (decided and approved; the API is the single authority — the
client and CLI mirror it and do not re-encode its semantics):

| Parameter | Type | Constraints | Default | Meaning |
| --- | --- | --- | --- | --- |
| `limit` | int | 1–100 | 50 | Maximum notes on one page. |
| `offset` | int | >= 0 | 0 | Notes skipped before the page. |
| `sort` | enum | `id`, `title` | `id` | Primary sort key. |
| `order` | enum | `asc`, `desc` | `asc` | Primary sort direction. |
| `q` | string | optional | absent | Case-insensitive substring match against `title` or `description`. |

- Out-of-contract values (non-integers, out-of-bounds numbers, unknown enum
  values) are rejected by FastAPI request validation (422) before any query
  runs.
- Ordering is total: the requested key and direction, then `id` ascending as
  tie-breaker, so successive pages never repeat or skip rows.
- The response stays a bare JSON array of note objects; consumers page with
  `offset += limit` until a shorter-than-`limit` or empty page. There is no
  total-count envelope.

Component responsibilities:

- API (`src/app/api/notes.py`, `src/app/api/crud.py`): declare the five
  optional parameters with `fastapi.Query` constraints. When at least one
  parameter is supplied, build a filtered, ordered, paginated select in the
  crud layer: `q` as an escaped `ilike('%<q>%')` on `title` OR `description`,
  then `ORDER BY <sort> <order>, id`, then `OFFSET`/`LIMIT`. When no
  parameter is supplied, keep the current `crud.get_all()` path untouched.
- Client (`packages/notes_client`): keyword-only optional arguments `limit`,
  `offset`, `sort`, `order`, `q` defaulting to `None`; only supplied values
  enter the httpx query string, so a no-argument call still sends exactly
  `GET /notes/` with no query string. The client forwards values without
  re-validating; the API remains the contract authority.
- CLI (`apps/notes_cli`): flags `--limit`, `--offset`, `--sort {id,title}`,
  `--order {asc,desc}`, `--q TEXT` mirroring the contract; output format
  stays `{id}: {title}` per line; absent flags mean the client is called
  without those arguments.

Compatibility and dependency states: all three changes are additive — new
optional query parameters on an existing route, new optional keyword
arguments on an existing method, new optional flags on an existing
subcommand. No schema, persisted-data, or response-shape changes. Existing
consumers of any boundary are unaffected unless they opt in.

Verification strategy: HTTP route tests through the real app (`TestClient`)
prove the contract and the zero-parameter regression at the public HTTP
boundary; client component tests with a capturing fake transport prove
argument serialization and the unchanged no-argument request; CLI
parse/print tests keep the existing injected-client pattern for flags and
output. None of those is the decisive product check: subtask 030 owns one
check that runs the real CLI through the production `NotesClient` against
the real running service, seeded through the public API with more notes than
the maximum page size and with colliding sort keys, asserting filtered,
sorted, paginated output on stdout.

Order logic: 010 stabilizes the contract at its authority before any
consumer adopts it (a request requirement); 020 depends only on that
contract; 030 depends on both and carries the end-to-end proof. Safe stop
points exist after each subtask: the service, then the client, then the CLI
each stand alone.

Risks and the way back:

- Contract mistakes harden into compatibility debt once consumers rely on
  the parameters; mitigated by completing 010 before consumer work starts.
  Rollback: the route change is additive and revertible without touching
  existing callers.
- Unstable ordering would silently repeat or drop rows across pages;
  mitigated by the `id` tie-breaker and an explicit multi-page stability
  test over rows with colliding sort keys.
- SQL `LIKE` wildcards in `q` (`%`, `_`) could change match semantics;
  mitigated by escaping them so `q` matches literally.
- Zero-parameter behavior drift (for example an implicit default
  `ORDER BY`) would break the preservation requirement; mitigated by leaving
  the zero-parameter path untouched and locking it with a regression test.
- Blast radius is the three packages; each subtask is independently
  revertible and no subtask rewrites code outside its own boundary.

### Implementation decisions and open questions

Decisions (approved when the user proceeded with the presented plan):

- Contract values as tabulated above, including chosen bounds (`limit`
  default 50, maximum 100), sort keys limited to stored columns (`id`,
  `title`), an `id`-ascending tie-break, and `q` as a case-insensitive
  substring match over `title` and `description`.
- Bare JSON array response; no envelope. Pagination is offset-based; a short
  or empty page signals the end.
- Zero-parameter requests keep the current unparameterized code path; the
  contract's defaults, including default ordering, apply only when at least
  one parameter is supplied.
- CLI flags mirror the parameter names (`--limit`, `--offset`, `--sort`,
  `--order`, `--q`).
- The client forwards parameters without re-validating them.

Open questions: none blocking execution. The plans remain `Draft`;
executing them still requires approval.

### Documentation

- Update in place, in the same change as the behavior: root `README.md`
  (service query capability), `packages/notes_client/README.md` (new
  `list_notes` arguments), `apps/notes_cli/README.md` (new flags). Each
  subtask owns its boundary's README.
- No new documentation structure, specification pages, or placeholders: the
  smallest structure that helps the reader is the three existing READMEs,
  and `docs/development/index.md` currently records no notes-query
  specification. The work stays within in-place updates, so the
  `docs/development/documentation.md` restructure guidance is not triggered.

### Task checklist

- [ ] tasks/20261105-notes-query-capability/010-api-query-contract.md —
  implement and stabilize the public query contract at the API; owns the API
  share of the capability, unparameterized API preservation, the
  contract-stability gate, and the service README. Blocks 020 and 030.
- [ ] tasks/20261105-notes-query-capability/020-client-query-support.md —
  mirror the contract in the reusable client; owns client behavior
  preservation, new client arguments, and the client README. Depends on 010.
- [ ] tasks/20261105-notes-query-capability/030-cli-query-and-production-path.md —
  expose the contract in the CLI and run the decisive production-path check;
  owns CLI options, CLI output and README, and the end-to-end proof. Depends
  on 010 and 020.

### Requirement verification

- Query capability (bounded pagination, stable sorting, text filtering):
  HTTP route tests through `TestClient` against the real app covering each
  parameter alone, combinations, bounds rejection, and multi-page stability
  over colliding sort keys. Boundary: public HTTP. Does not cover a real
  network server; that is covered by the 030 decisive check.
- Unparameterized API preservation: regression route test asserting the
  no-parameter response is today's full-array behavior via the untouched
  `crud.get_all()` path. Boundary: public HTTP.
- Client behavior preservation and new arguments: client component tests
  with a capturing fake transport asserting the no-argument request stays
  exactly `GET /notes/` and supplied arguments serialize to the query
  string. Boundary: package API. Does not cover the live service; covered by
  the 030 decisive check.
- Contract stability before consumer reliance: an ordering constraint on
  execution, enforced by subtask dependencies; evidence is 010's completed
  requirement verification before 020 work begins. Not a testable runtime
  behavior.
- CLI options and production-path proof: the decisive check owned by 030 —
  real CLI invocation through the production `NotesClient` against a real
  `uvicorn`-served service, seeded through the public API with more notes
  than the maximum page size, asserting filtered/sorted/paginated stdout.
  The exact invocation is recorded in the 030 plan. Injected-fake-client CLI
  tests are supporting evidence only and cannot satisfy this requirement.
- README currency: each maintained README states the supported behavior when
  its subtask completes; verified by review in the same change as the code.
