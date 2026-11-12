# Notes query capability across API, client, and CLI

Add a supported notes-query capability for bounded pagination, stable sorting,
and optional text filtering across the public API, reusable Python client, and
CLI, while preserving current unparameterized API and client behavior. The
query contract must be settled at the API boundary before either consumer
adopts it. This file records a `Draft` plan; implementation has not started.

## Requirements checklist

- [ ] The public notes API supports bounded pagination, stable sorting, and
  optional text filtering under one documented query contract.
- [ ] Unparameterized API requests preserve current behavior and response
  shape.
- [ ] `NotesClient.list_notes()` called without query options preserves its
  current request and return behavior.
- [ ] The public contract is settled and implemented at the API boundary
  before the client or CLI adopts it.
- [ ] The CLI exposes the supported query options, and a decisive check
  traverses the real CLI, production client transport, and real running
  service together.
- [ ] The maintained service, client, and CLI READMEs describe their
  supported behavior in the change that implements it.

## Questions and decisions

- Decision (user-approved 20261105): the capability is `limit`/`offset`
  bounded pagination, a `sort` key with an `order` direction, and a `q`
  substring filter over title and description, with a bounded `limit` and an
  `id` tie-break so pages are stable. The full contract is recorded in
  subtask 010. Values proposed in the subtask Draft plans (maximum `limit`
  100, case-insensitive `q`, CLI flags mirroring the API parameter names)
  take effect when those plans are approved.
- Verification approach (decided at planning): the decisive CLI check starts
  a real uvicorn service process from a temporary working directory — which
  isolates the service's CWD-relative SQLite database — seeds it through the
  public API, and invokes the installed `notes` console script through the
  production client transport. The exact invocation is recorded in subtask
  030. The check must not replace the required production client-to-service
  path with mocks or an in-process transport.

## Supporting details

- The service mounts its notes router at `/notes`. Its collection route
  currently returns every note from an unparameterized database select as a
  JSON array.
- The SQLite notes table has `id`, `title`, and `description` columns.
- Service tests use FastAPI `TestClient`; current route coverage only checks
  that collection reads return a list and that creation succeeds.
- `NotesClient` wraps an injected transport. Its environment constructor
  creates a real `httpx.Client`; `list_notes()` currently requests
  `/notes/` without parameters and returns decoded JSON.
- The CLI has a `list` subcommand and accepts an injected client for tests.
  Its normal path constructs `NotesClient` from the environment.
- The root README and package READMEs currently describe unparameterized
  behavior and are the maintained documentation locations for these
  audiences.
- The service, client, and CLI are independently maintained public or
  application boundaries, so each owns a dependent subtask. Inspected on
  2026-11-05.

## Subtasks

- [ ] tasks/20261105-notes-query-capability/010-api-query-contract.md
- [ ] tasks/20261105-notes-query-capability/020-client-query-support.md
- [ ] tasks/20261105-notes-query-capability/030-cli-query-and-production-path.md

## Implementation plan

Status: Draft

### Design

The API owns the public query contract and implements all filtering, sorting,
and pagination semantics. It must preserve the existing no-parameter route
behavior. The reusable client forwards optional query options without
duplicating service semantics, while its no-argument call remains
behavior-compatible. The CLI exposes the stabilized options and delegates
through that same production client.

The API subtask is the compatibility gate: contract decisions and API
verification precede client adoption; client support precedes CLI support.
The CLI subtask owns one decisive automated integration check that invokes
the real CLI through the production `NotesClient` transport against a real
running service. Component tests with fakes support this evidence but do not
replace it.

Risk and rollback: an ambiguous query contract or unstable ordering can make
pagination incompatible or inconsistent once consumers rely on it. Resolve
the contract at the API milestone and verify deterministic pages before
consumer work. Changes are additive across independently owned boundaries;
if a boundary fails compatibility review, revert that subtask before
proceeding, preserving the prior API, client, and CLI behavior.

### Implementation decisions and open questions

- Preserve the current bare-array response and no-parameter behavior.
- Keep contract specifics open as listed above; settle them before API
  implementation and before consumer work.
- The CLI's real-service integration harness remains required. Decide its
  server-process dependency and setup without substituting a mock or
  in-process transport.

### Documentation

- Update the root README for the API contract.
- Update `packages/notes_client/README.md` for client usage.
- Update `apps/notes_cli/README.md` for CLI options.
- Keep each update with the behavior it documents; no separate specification
  page is planned.

### Task checklist

- [ ] Complete tasks/20261105-notes-query-capability/010-api-query-contract.md
  before consumer work; it owns API contract, API compatibility, and root
  README.
- [ ] Complete tasks/20261105-notes-query-capability/020-client-query-support.md
  after 010; it owns client compatibility and client README.
- [ ] Complete tasks/20261105-notes-query-capability/030-cli-query-and-production-path.md
  after 010 and 020; it owns CLI options, CLI README, and production-path
  proof.

### Requirement verification

- Bounded pagination, stable sorting, filtering, and the public contract:
  API route tests through the real FastAPI application. These tests do not
  prove network-server or consumer behavior.
- Unparameterized API preservation: a route regression test verifies the
  current full-array response without query options.
- Client compatibility: a client test verifies the no-argument request and
  result through `NotesClient`; it does not prove service semantics.
- Contract-first ordering: the API subtask's contract and route verification
  must be complete before the client subtask begins.
- CLI capability and production path: the required real CLI → production
  client transport → running service integration check asserts observable
  query behavior. Fake-client CLI tests are supporting evidence only.
- Documentation: review each maintained README against behavior implemented
  at its corresponding boundary.

### Additional implementation verification

Run the focused service, client, and CLI suites, followed by the broader
available suite. These checks supplement, but do not replace, the evidence
above.