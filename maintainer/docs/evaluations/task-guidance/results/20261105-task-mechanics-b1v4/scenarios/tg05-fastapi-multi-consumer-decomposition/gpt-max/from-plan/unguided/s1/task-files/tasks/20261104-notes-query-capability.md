# Notes Query Capability

Plan a supported notes-query capability across the public API, reusable Python
client, and CLI.

## Requirements checklist

- [ ] The public notes API supports bounded pagination, stable sorting, and
  optional text filtering.
- [ ] The reusable Python client and CLI expose the same query capability.
- [ ] Calls that omit query options preserve current unparameterized API and
  client behavior.
- [ ] The public query contract is settled before client and CLI consumers
  depend on it.
- [ ] Verification proves the production CLI-to-client-to-service path.

## Questions and decisions

- **Requirement question:** What exact pagination parameter names, bounds, and
  parameterized response shape should the API publish?
- **Requirement question:** Which sort fields and directions are supported,
  and which deterministic tie-breaker makes ordering stable?
- **Requirement question:** Which note text fields does filtering search, and
  what matching semantics should it use?
- **Design decision:** How should the CLI present optional filtering and
  pagination while retaining its current `notes list` behavior?

## Supporting details

- The API collection route is `GET /notes/`; without parameters it currently
  returns all notes as a JSON array.
- `NotesClient.list_notes()` currently makes an unparameterized request and
  returns the decoded response.
- The CLI's `notes list` command prints each note's ID and title through
  `NotesClient`.
- The API uses FastAPI and the database access layer; the client uses HTTPX.
- Existing focused tests cover basic API listing, client listing, and CLI
  listing independently. They do not establish the production CLI-to-service
  connection.
- Documentation currently resides in the root README and the client and CLI
  package READMEs. There is no `docs/index.md`.

## Implementation plan

Status: Draft

### Design

Treat the public API query contract as the compatibility boundary that must be
decided first. The API owns the parameter names, validation, response behavior,
filtering semantics, supported sort choices, and deterministic ordering. The
client then exposes matching optional arguments and forwards them to the
collection endpoint; the CLI exposes those same capabilities by calling the
client. Calls that supply no query options retain the current unparameterized
API JSON-array response, the client's decoded-list result, and the CLI's
existing list output.

Keep the API, client, and CLI as one end-to-end capability rather than
independent deliverables. Their public compatibility boundaries require
focused tests and documentation at each owner, while one integration test must
traverse the real CLI, HTTP client, API, and service together. The current
separate unit/component tests alone cannot prove that production path.

### Ordered work

1. Resolve the public API contract questions below before implementation.
2. Implement bounded pagination, stable sorting, and optional text filtering
   in the API and database query path.
3. Verify query combinations, bounds, stable ordering, filtering, and
   unparameterized behavior through API tests.
4. Add optional matching query arguments to the reusable client, preserve
   `list_notes()` with no arguments, and test query forwarding and compatibility.
5. Add corresponding CLI options and pass them through the production client.
6. Add an integration test that drives the real CLI through the HTTP client to
   the service; verify output and option propagation without substituting a
   mock for that connection.
7. Update the root, client, and CLI user documentation to describe only the
   implemented contract, then run focused tests across the changed boundaries.

### Order, risks, and rollback

The public contract blocks consumer work: settling it first avoids mismatched
parameters or response assumptions between API, package, and CLI. API
implementation and tests establish the behavior that downstream consumers
will use. The real-path test is the decisive connection check after all three
layers are wired. Documentation follows implementation so it describes
supported behavior rather than a target.

The main risk is breaking callers that rely on an unparameterized JSON array
or existing client and CLI behavior. Keep the no-option path explicitly
covered at each boundary. If a parameterized contract proves incompatible or
cannot be implemented safely, revert the coordinated API/client/CLI changes
and retain the existing behavior; do not ship partially compatible consumers.

### Implementation decisions and open questions

- The task includes the API, reusable client, CLI, their focused tests, and
  user-facing documentation.
- No exact parameter names, bounds, response shape for parameterized calls,
  filter matching semantics, sort fields, or CLI syntax have been approved.
  Resolve these as public-contract decisions before implementation.
- Existing no-option behavior is a compatibility constraint, not an
  opportunity to change the response shape.
- No implementation or test shortcuts may replace the required real
  CLI-to-client-to-service verification.

### Documentation

Update the root README for the public API contract, the client README for its
optional query arguments, and the CLI README for its query options. Keep
parameter names and semantics consistent across all three, and do not document
unimplemented behavior as current guidance.

### Task checklist

- [ ] Decide and record the public API query contract.
- [ ] Implement and test the API query behavior and no-option compatibility.
- [ ] Implement and test reusable-client query forwarding and compatibility.
- [ ] Implement and test CLI options and existing list behavior.
- [ ] Verify the real CLI-to-client-to-service path.
- [ ] Update the root, client, and CLI READMEs.
- [ ] Run focused tests and record requirement evidence.

### Requirement verification

- **API query capability and compatibility:** API tests exercise bounded
  pagination, supported sort stability, optional text matching, combinations,
  invalid bounds, and the no-parameter JSON-array response through the actual
  route and database-backed test setup. They do not prove client or CLI
  forwarding.
- **Reusable client capability and compatibility:** client tests verify
  omitted arguments retain the existing request/result behavior and supplied
  options reach the expected endpoint as query parameters. They do not prove
  API semantics.
- **CLI capability and production path:** an integration test invokes the CLI
  with query options against the real HTTP client and notes service and checks
  the resulting output. This is the decisive evidence for the connected
  production path; mock-only CLI tests do not satisfy it.
- **Public contract precedes consumer reliance:** review the finalized API
  contract and confirm the client and CLI implementation and documentation
  match it.

### Additional implementation verification

Run the focused API, client, and CLI test suites after the decisive checks.