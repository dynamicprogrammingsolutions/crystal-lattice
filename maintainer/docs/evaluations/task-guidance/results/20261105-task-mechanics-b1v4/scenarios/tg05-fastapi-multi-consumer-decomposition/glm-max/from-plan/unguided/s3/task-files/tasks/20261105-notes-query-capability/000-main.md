# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable
sorting, and optional text filtering — to the public notes collection
endpoint, the reusable `notes-client` package, and the `notes` CLI, in
dependency order, while preserving current unparameterized behavior at
every boundary.

## Requirements checklist

- [ ] `GET /notes/` supports bounded pagination, stable sorting, and optional text filtering according to the contract decisions approved in this file. (owned by `010-api-query-endpoint.md`)
- [ ] The parameterized public contract — parameter names, bounds, sort syntax and field allowlist, filter semantics, response shape — is approved and recorded in this file before `020` or `030` execution begins. (gate; recorded here, implemented by `010`)
- [ ] Current unparameterized behavior is preserved at each boundary: `GET /notes/` with no query parameters returns the full collection as a JSON array, `NotesClient.list_notes()` with no arguments sends the same request and returns the same result, and `notes list` with no flags produces the same output. (owned by `010`, `020`, and `030` respectively)
- [ ] `NotesClient.list_notes()` exposes the capability through optional parameters and forwards them to the service as query parameters. (owned by `020-client-query-parameters.md`)
- [ ] `notes list` exposes the capability through flags that pass through the real `NotesClient`; the CLI performs no filtering, sorting, or pagination of its own. (owned by `030-cli-query-options.md`)
- [ ] One decisive automated end-to-end check invokes the CLI entry point over the real `notes_client` HTTP transport against a live service instance and proves server-side pagination, sorting, and filtering on the production path. (owned by `030`)
- [ ] Each boundary's maintained README describes the shipped capability in the same change that makes it true. (owned by `010`, `020`, `030` for the root, client, and CLI READMEs respectively)

## Questions and decisions

The four contract decisions below are unresolved material decisions. Each
recommendation preserves compatibility, but recommendations are not
requirements until approved. `010` execution begins by settling these with
the user and recording the outcome here.

1. **Parameterized response shape.** Should `GET /notes/` keep returning a
   bare JSON array when query parameters are supplied, or switch to an
   envelope (items plus total/limit/offset)? *Recommendation:* keep the JSON
   array for all requests; callers detect the final page by receiving fewer
   than `limit` items. One shape, no breaking change, no total-count query.
   An envelope would change the collection shape and force client unwrapping.

2. **Pagination parameters and bounds.** *Recommendation:* `limit` and
   `offset`. Both optional; absent `limit` means unrestricted (today's
   behavior), present `limit` must satisfy 1–100; absent `offset` means 0,
   present `offset` must be ≥ 0. Violations rejected with 422. A `page` /
   `page_size` scheme was considered and set aside: offset composes with
   stable sorting and needs no total count.

3. **Sorting.** *Recommendation:* optional `sort` value of `<field>` or
   `-<field>`; allowed fields are `id`, `title`, `description` (the only
   columns in the schema); ascending by default; an explicit `id` ascending
   tie-break applies whenever sorting is requested so equal keys order
   deterministically; absent `sort` means no `ORDER BY` (unchanged
   behavior). Invalid field or syntax rejected with 422.

4. **Text filtering.** *Recommendation:* optional `q`; case-insensitive
   substring match against `title` or `description`, applied before ordering
   and slicing; absent `q` means unfiltered. A narrower title-only match is
   the alternative; the choice should follow the intended CLI/user search
   behavior.

Boundary-local decisions (client method signature, CLI flag names) are
recorded in the respective subtask files.

## Supporting details

- Service: FastAPI app in `src/app`; router mounted at prefix `/notes`;
  `GET /notes/` calls `crud.get_all()`, which is
  `database.fetch_all(notes.select())`. No route accepts query parameters
  today.
- Schema (`src/app/db.py`): sqlite table `notes` with columns `id`,
  `title`, `description`. There are no timestamp columns, so sortable
  fields are limited to these three. The database URL is
  `sqlite:///./notes.db` — a file relative to the server's working
  directory — and `metadata.create_all(engine)` runs at import time, so all
  existing API tests share one file-backed database; new query tests need
  controlled seeding and cleanup.
- Models (`src/app/api/models.py`): `NoteCreate` (`title`, `description`),
  `Note` adds `id`.
- Existing API tests (`src/tests/`) use FastAPI `TestClient` over the real
  app, so lifespan connects the database and requests traverse routing,
  handler, crud, and sqlite.
- Client (`packages/notes_client`): `NotesClient(transport)`;
  `from_environment()` builds a real `httpx.Client` with base URL from
  `NOTES_API_URL` (default `http://127.0.0.1:8000`);
  `list_notes()` is `transport.get("/notes/").json()`. Package tests inject
  a hand-rolled transport stub returning `[]`; nothing asserts on outgoing
  requests yet.
- CLI (`apps/notes_cli`): `list_command(client)` prints `{id}: {title}`;
  `main(argv, client)` uses argparse with a required `list` subcommand;
  console script `notes = notes_cli.cli:main`. Tests inject a fake client.
  No live-service test harness exists anywhere in the repository yet; the
  end-to-end fixture in `030` is new test infrastructure.
- Documentation claims that will need updating: root `README.md` ("the
  collection route currently returns every note as a JSON array" — still
  true, extend with the capability), client `README.md` ("list_notes()
  currently returns the unparameterized collection"), CLI `README.md`
  ("notes list to print every note").
- All three components are independently maintained (separate
  `pyproject.toml`, README, tests, versions at 0.1.0). Per `AGENTS.md`,
  public HTTP, package, and application compatibility boundaries justify
  separate deliverables; file layout alone does not.
- No `tasks/` directory or specification existed before this task file.

## Subtasks

- [ ] tasks/20261105-notes-query-capability/010-api-query-endpoint.md
- [ ] tasks/20261105-notes-query-capability/020-client-query-parameters.md
- [ ] tasks/20261105-notes-query-capability/030-cli-query-options.md

## Implementation plan

Status: Draft

### Design

One server-side capability, mirrored verbatim by two consumers. The
collection endpoint composes the query as filter, then stable order, then
offset/limit slicing. Every parameter is optional, and "absent" always means
today's exact behavior, which is what makes the unparameterized-compatibility
requirement hold structurally rather than by careful testing alone.

The three subtasks map one-to-one to the three compatibility boundaries —
public HTTP API (`010`), reusable Python package (`020`), and application
(`030`) — because each is independently maintained and versioned, not
because of file layout. The contract decisions in this file's Questions
section are the single source of truth; `020` and `030` implement exactly
the approved contract with no local deviations, which is how contract drift
across three packages is prevented.

Planned interfaces (all pending contract approval):

- API: `GET /notes/?limit=&offset=&sort=&q=` with validated bounds and a
  sort-field allowlist; response stays a JSON array per recommendation 1.
- Client: `list_notes(self, *, limit=None, offset=None, sort=None, q=None)`;
  unset values are omitted from the query string.
- CLI: `notes list --limit N --offset N --sort FIELD[-] --query TEXT`.

Compatibility: additions are keyword-only/optional everywhere; no persisted
data changes; OpenAPI for the HTTP boundary derives automatically from the
route signature, so no generated-docs step is needed.

### Order logic

Execution order is `010` → `020` → `030`, and the dependency is real, not
convenience: the user requirement is that the public contract be stable
before consumers rely on it, so `020` (which sends the parameters) must not
begin until `010`'s contract is approved and implemented; `030` must call
the real client method, so it depends on `020` (and transitively `010`).
Each milestone leaves a consistent, independently shippable state: after
`010`, HTTP consumers have the capability; after `020`, package consumers
do; after `030`, the production path is proven end-to-end. Stopping after
any milestone is safe.

### Risks and the way back

- The whole change is additive behind optional parameters; the way back at
  each boundary is reverting that boundary's commit. Unparameterized code
  paths are touched only to thread optional values through.
- Response-shape decision is the largest contract risk: choosing an envelope
  would change the collection shape for parameterized callers. The
  recommendation avoids this; if an envelope is preferred, it must be
  decided before `010` is implemented.
- User-driven `ORDER BY` is an injection/abuse surface; mitigated by a
  closed field allowlist and fixed tie-break.
- Case-insensitive matching and `LIKE` wildcard handling on sqlite have
  engine nuances; `010`'s tests pin the chosen semantics and document the
  ASCII-scope limitation.
- The file-backed shared sqlite (`./notes.db`) makes seed isolation a real
  concern for `010` tests and for the `030` end-to-end fixture; both plans
  address it (seed/cleanup, and a subprocess server in a temporary working
  directory respectively).
- The `030` end-to-end fixture is new shared test infrastructure (subprocess
  uvicorn, port readiness); flakiness risk is handled with a random free
  port and a readiness poll with timeout.

### Verification strategy

Each boundary carries its own focused automated evidence, and the product
connection has exactly one decisive check: `030`'s end-to-end test, which
traverses the real CLI entry point, the real `notes_client` over a real
network transport, and a live uvicorn-served service together. Lower-level
tests (API tests through the real app; client component tests on the
prepared httpx request; CLI flag-mapping test with an injected fake) prove
each layer's own contract but are not counted as production-path evidence.
A final cross-boundary regression run confirms all unparameterized behaviors
in one pass.

### Implementation decisions and open questions

- The four contract decisions in the Questions section are open and gate
  `010`; recommendations are recorded there.
- Resolved locally: contract conformance for `020`/`030` is achieved by
  implementing the approved contract verbatim, with any deviation escalated
  back to this file rather than decided downstream.
- Resolved locally: verification ownership follows boundaries (see
  Requirement verification), so no boundary duplicates another's evidence.

### Documentation

- Root `README.md`, `packages/notes_client/README.md`, and
  `apps/notes_cli/README.md` are updated by their owning subtasks in the
  same change as the code that makes the claims true.
- No new documentation pages or directories; the existing three-README
  structure is the smallest structure that reaches each audience, per
  `docs/development/documentation.md`.

### Task checklist

- [ ] Settle the four contract decisions with the user and record the approved outcomes in the Questions section, adjusting requirements if approval changes them.
- [ ] Execute `tasks/20261105-notes-query-capability/010-api-query-endpoint.md` (approve its Draft plan first).
- [ ] Execute `tasks/20261105-notes-query-capability/020-client-query-parameters.md`.
- [ ] Execute `tasks/20261105-notes-query-capability/030-cli-query-options.md`.
- [ ] Final cross-boundary regression: run the API, client, and CLI suites together and confirm the three unparameterized behaviors.
- [ ] Confirm each boundary's README matches shipped behavior; write completion entries in each subtask, then in this file.

### Requirement verification

- Capability at the HTTP boundary → `010` API tests through `TestClient`
  over the real app (routing, handler, crud, sqlite all real). Deliberately
  not covered: real-network socket transport (owned by `030`'s end-to-end),
  non-sqlite engines.
- Package parameter forwarding → `020` component tests asserting on the
  prepared httpx request, so httpx's real query serialization is exercised;
  the stub replaces only the server. Deliberately not covered: a live server
  inside the client package — the package does not depend on the service;
  contract conformance is proven by `010`'s tests plus `030`'s end-to-end
  through this real client.
- CLI flag mapping → `030` component test with an injected fake client.
  Not production-path evidence; the decisive production-path evidence is
  `030`'s end-to-end test named in the checklist above.
- Unparameterized compatibility → per-boundary regression tests (no-params
  HTTP, no-arg client call, no-flag CLI run).
- Documentation → README inspection at each boundary in the same change as
  the code.
- Deliberately out of scope everywhere: load/performance testing, hosted
  deployment, installer smoke of the `notes` console script (optional manual
  smoke listed in `030`).

### Additional implementation verification

- After `030`, one manual pass: start the service, run the installed CLI
  with flags, confirm output (covers the console-script entry point that
  automated tests bypass by calling `main()` directly).
