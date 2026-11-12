# Notes query capability across API, client, and CLI

Add one supported notes-query capability — bounded pagination, stable sorting, and optional text filtering — through the three independently maintained boundaries in this repository: the FastAPI notes service (public HTTP), the `notes-client` Python package, and the `notes` CLI. Current unparameterized behavior is preserved at every boundary, the public HTTP contract is stable before consumers rely on it, and the CLI proves the real production client-to-service path.

## Requirements checklist

- [ ] R1. The public `GET /notes/` collection endpoint supports bounded pagination, stable sorting, and optional text filtering via query parameters, per the approved contract decisions recorded in subtask 010.
- [ ] R2. Unparameterized `GET /notes/` behavior is preserved: 200, the full collection as a JSON array, and the same item shape. Existing no-argument client calls issue no query parameters, and `notes list` with no options keeps its current output.
- [ ] R3. The HTTP contract — parameter names, defaults, bounds, validation errors, sortable keys and direction, ordering with tie-break, and text-match semantics — is decided, recorded, and user-documented before the client or CLI deliverables depend on it. Client and CLI work is gated on completion of subtask 010.
- [ ] R4. `NotesClient.list_notes()` exposes the capability and forwards parameters to the service. A no-argument call issues the same parameterless request as today and returns the same shape.
- [ ] R5. The CLI `notes list` command exposes the capability through the reusable client, and its production client-to-service path (real CLI invocation → `NotesClient.from_environment()` → real HTTP → running service) is proven by the named decisive check in subtask 030.
- [ ] R6. Each boundary's maintained documentation — root `README.md`, `packages/notes_client/README.md`, `apps/notes_cli/README.md`, and the developer docs index (`docs/development/index.md`) — describes or reflects the new capability in the same change as the behavior it claims (repository documentation policy).

## Open design decisions

The request fixes the compatibility outcome but not how pagination defaults interact with it. A finite default page size can truncate the currently unparameterized full-list response, while a legacy no-parameter path preserves it. Decide parameter names, defaults, bounds, validation responses, sortable keys and direction, deterministic tie-break, and text-match semantics before implementation. Do not mark the contract stable until the chosen behavior satisfies R2.

## Subtasks

- [ ] tasks/20261029-notes-query-capability/010-api-query-contract.md — owns R1, R2, R3, and the API part of R6; gate for 020 and 030.
- [ ] tasks/20261029-notes-query-capability/020-client-query-parameters.md — owns R4 and the client part of R6.
- [ ] tasks/20261029-notes-query-capability/030-cli-query-options.md — owns R5 and the CLI part of R6.

## Supporting details

Facts from repository investigation (20261029):

- Service: `src/app/main.py` mounts the `src/app/api/notes.py` router at `/notes`. `GET /notes/` returns `crud.get_all()` (`src/app/api/crud.py`), which is `database.fetch_all(notes.select())` — a plain JSON array, no envelope. Note fields are `id`, `title`, and `description`; the SQLite schema declares the text columns as `String(50)` in `src/app/db.py`, while the Pydantic request model uses unconstrained `str` fields. Other CRUD routes are separate endpoints and untouched by this work.
- Storage: file-backed SQLite `sqlite:///./notes.db` via `databases` + SQLAlchemy; `metadata.create_all(engine)` runs at import time (`src/app/db.py`) and creates `notes.db` in the current working directory; the app lifespan connects/disconnects.
- The three deliverables are independent: root `pyproject.toml` (service), `packages/notes_client` (`notes-client` 0.1.0, depends on `httpx`, own test suite), `apps/notes_cli` (`notes-cli` 0.1.0, console script `notes = notes_cli.cli:main`, no declared dependencies). Neither subpackage is installed by default and no pytest or runner configuration exists, so suites must be run with explicit import paths (e.g., `PYTHONPATH=src`, `PYTHONPATH=packages/notes_client`).
- Current test harnesses stub their boundaries: client tests inject a fake transport returning `[]` (`packages/notes_client/tests/conftest.py`); CLI tests inject a fake client (`apps/notes_cli/tests/conftest.py`). Existing tests are therefore supporting evidence only; decisive evidence for this work must cross real boundaries.
- `apps/notes_cli/tests/test_cli.py` calls `list_command` without importing it; the current CLI suite's state must be confirmed at execution start and the missing import is an in-scope harness repair to report.
- Documentation today: root `README.md` states the collection route "returns every note as a JSON array"; `packages/notes_client/README.md` and `apps/notes_cli/README.md` describe unparameterized listing; `docs/development/index.md` records that no notes-query specification exists. Documentation guidance requires reading `docs/development/documentation.md` before restructuring docs (done; no restructuring planned).

## Execution plan

Status: Draft

Design:

- Ownership follows the repository's three compatibility boundaries. The service (`src/app`) owns the HTTP contract and query execution: `crud.py` gains a single query-building path that applies filtering, contract-approved stable sorting, and pagination to the SQLAlchemy select, so ordering, filtering, and paging are evaluated in SQLite, not Python. The client (`packages/notes_client`) owns parameter serialization: optional keyword arguments on `list_notes()`, with unset values omitted from the query string so a no-argument call emits the same request as today; the parsed JSON list return shape is unchanged. The CLI (`apps/notes_cli`) owns argument parsing and output formatting; its options mirror the contract and forward to the client.
- Parameter names and other query semantics remain open until finalized in subtask 010. Any finite default must preserve the full collection for unparameterized requests; subtask 010 must resolve this explicitly before consumers rely on the contract.
- Compatibility: no envelope, no changed fields, and existing routes untouched. Preserve R2 while adding the capability.
- Execution order is dependency-driven: 010 finalizes and documents the contract and lands the endpoint (contract becomes stable), then 020 extends the client against that stable contract, then 030 extends the CLI and proves the production path end to end. No work starts in 020/030 before 010 completes.
- Verification strategy: decisive evidence per boundary — service tests through `TestClient(app)` against the real SQLite schema; client integration test using the real `httpx` client (production constructor path) against a real running server; CLI decisive check running the installed `notes` console script as a subprocess against a real server with `NOTES_API_URL` set (exact invocation named in 030). Stub-based unit tests remain supporting evidence only.

### Implementation decisions and open questions

1. Contract values (parameter names, defaults, bounds, validation responses, sort keys and direction, tie-break, match semantics, and how pagination defaults preserve the unparameterized full-list behavior) are material because they are public HTTP, package, and CLI surfaces. Resolve and record them in 010 before implementing or documenting contract claims. A finite limit default must not silently truncate the unparameterized response.
2. Client and CLI decisive checks use a real server process (uvicorn) rather than `ASGITransport`/`TestClient`, keeping the production transport honest (real sockets, lifespan-driven DB connection, base URL handling) at modest harness cost.
3. CLI decisive check prefers an ephemeral venv with editable installs and the real `notes` console script; documented fallback is `PYTHONPATH` plus `python -c "from notes_cli.cli import main; main([...])"` if packaging cannot install — any fallback use is recorded as a deviation in 030.
4. Repair the missing `list_command` import in `apps/notes_cli/tests/test_cli.py` as an in-scope harness fix.
5. No separate specification page or new docs directories; the contract is documented in root `README.md` (smallest structure that serves API consumers). `docs/development/index.md` stays accurate as-is unless a target-first specification is requested.

### Documentation

- Root `README.md` — API consumers; collection-route section updated with the new parameters in the same change as the endpoint (subtask 010).
- `docs/development/index.md` — developers; its "No notes-query specification exists" note is refreshed in subtask 010 so it does not contradict the newly documented contract.
- `packages/notes_client/README.md` — client package users; updated with `list_notes()` parameters in subtask 020.
- `apps/notes_cli/README.md` — CLI users; updated with the new `notes list` options in subtask 030.
- No new pages, placeholder sections, or spec directories.

### Task checklist

- [ ] tasks/20261029-notes-query-capability/010-api-query-contract.md — contract decided/recorded, endpoint implemented, service tests, root README (gate for 020/030)
- [ ] tasks/20261029-notes-query-capability/020-client-query-parameters.md — client capability, client integration evidence, package README
- [ ] tasks/20261029-notes-query-capability/030-cli-query-options.md — CLI options, CLI README, decisive end-to-end production-path check
- [ ] Final cross-boundary verification: run all three suites and refresh requirement evidence in the task files

### Requirement verification

- R1 → 010 decisive evidence: service tests through `TestClient(app)` (real app + SQLite) covering approved pagination bounds and invalid-input responses, pagination windows, every approved sort mode plus stability under duplicate primary-sort values, approved text matching and non-matching, and combinations; re-traversed in production mode by 030's end-to-end run.
- R2 → 010: service test asserting an unparameterized `GET /notes/` returns 200 with the full collection as a JSON array of the seeded notes; 020 asserts the client no-arg request carries no query parameters; 030's decisive run includes a no-option invocation.
- R3 → process gate: 010 must be complete (contract recorded and README claims landed) before 020 or 030 begin, enforced by their `Depends On` declarations.
- R4 → 020 decisive evidence: integration test running the real client (`NotesClient.from_environment()` with `NOTES_API_URL`) against a real uvicorn-served app, asserting forwarded parameters produce correctly filtered/ordered/windowed results and that a no-arg call matches the pre-change response for the same data.
- R5 → 030 decisive evidence: the named end-to-end check (exact invocation in that file) traversing CLI → `from_environment()` → real HTTP → real app → SQLite, asserting output content, order, and run-to-run stability.
- R6 → per-subtask: README updates land in the same change set as the behavior; confirmed in the docs-consistency sweep in Additional implementation verification.

### Additional implementation verification

- Run all three suites (existing and new tests) with correct import paths and confirm they collect and pass cleanly, including pre-existing tests as regression evidence.
- Confirm documented claims match implemented behavior across the three READMEs after all subtasks complete.
- Watch the `notes.db` working-directory side effect: run suites from a controlled working directory so test artifacts do not pollute the tree unexpectedly.
