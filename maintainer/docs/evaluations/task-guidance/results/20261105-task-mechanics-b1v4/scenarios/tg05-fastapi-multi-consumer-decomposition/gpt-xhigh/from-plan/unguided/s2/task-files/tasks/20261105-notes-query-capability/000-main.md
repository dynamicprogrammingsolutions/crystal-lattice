# Notes query capability across API, client, and CLI

Add one supported notes-query capability across the public HTTP API, reusable
Python client, and CLI. The capability includes bounded pagination, stable
sorting, and optional text filtering. Preserve the current behavior when the
collection is requested without query options.

## Requirements checklist

- [ ] `GET /notes/` supports bounded pagination, stable sorting, and optional
  text filtering under one approved, documented public contract. (owned by
  `010-api-query-endpoint.md`)
- [ ] The HTTP contract is agreed and recorded before the client or CLI
  depends on it. (gate; owned by `010`)
- [ ] Requests without query options retain the current public behavior: the
  API returns the full collection as a JSON array, the client makes the
  existing unparameterized request and returns its parsed result, and the
  CLI's unparameterized list invocation behaves as it does today. (owned by
  `010`, `020`, and `030`)
- [ ] The reusable Python client exposes the approved query capability and
  forwards it to the service. (owned by `020-client-query-parameters.md`)
- [ ] The CLI exposes the approved query capability through the reusable
  client, without implementing query semantics itself. (owned by
  `030-cli-query-options.md`)
- [ ] Automated evidence traverses the real CLI, production client HTTP
  transport, and running notes service together, proving server-side
  pagination, sorting, and filtering. (owned by `030`)
- [ ] Maintained user documentation for the API, client, and CLI is updated
  with the behavior each boundary supports. (owned by `010`, `020`, and
  `030` respectively)

## Questions and decisions

These material contract decisions remain open. Record approved answers here
before implementing the endpoint; client and CLI work must follow that
contract rather than independently selecting semantics.

- **Pagination:** parameter names, whether page/size or limit/offset is used,
  the maximum page size, defaults, and invalid-value behavior.
- **Sorting:** public syntax, supported fields, direction representation,
  deterministic tie-breaking, and behavior when sort is absent.
- **Text filter:** parameter name, which note fields are searched, matching
  semantics (including case and wildcard treatment), and behavior for empty
  input.
- **Parameterized response:** whether queried collection responses remain
  bare arrays or use another shape. The unparameterized response remains a
  JSON array.
- **Consumer interfaces:** client argument names/signature and CLI option
  names, consistent with the approved HTTP contract.

## Supporting details

- The FastAPI router is mounted at `/notes`; `GET /notes/` currently calls
  `crud.get_all()`, which fetches every row from the `notes` table.
- The schema contains `id`, `title`, and `description`. There are no timestamp
  columns.
- The reusable `notes_client.NotesClient.list_notes()` currently calls
  `GET /notes/` without parameters and returns the decoded JSON.
- The CLI's `list` command uses the client and prints note IDs and titles.
- Existing API, client, and CLI tests respectively use FastAPI `TestClient`,
  a transport stub, and an injected fake client. None proves the real
  CLI-to-service connection.
- Maintained user documentation currently lives in the root README, client
  README, and CLI README. There is no `docs/index.md`; the documentation
  guidance is in `docs/development/documentation.md`.

## Subtasks

- [ ] `tasks/20261105-notes-query-capability/010-api-query-endpoint.md`
- [ ] `tasks/20261105-notes-query-capability/020-client-query-parameters.md`
- [ ] `tasks/20261105-notes-query-capability/030-cli-query-options.md`

## Implementation plan

Status: Draft

### Design

The API owns query semantics and validation. The client represents the
approved request contract and forwards options without reinterpreting it.
The CLI maps user options to the client and leaves filtering, sorting, and
pagination to the service. The API contract, including the parameterized
response shape, must be settled before consumer implementation begins.

The API, client package, and CLI are separately maintained public boundaries,
so each has an owning subtask and boundary-level regression evidence. The
production connection between them has one decisive check: an automated
CLI-to-live-service run using the real reusable client and real HTTP
transport.

### Order logic

Execute `010` before `020`, then `030`. The client cannot rely on a query
contract until the API contract is approved and implemented; the CLI in turn
depends on the client interface. Each milestone leaves its owned boundary
with focused tests and documentation, while the final CLI integration check
proves that the connected production path honors the complete query.

### Risks and the way back

- Unsettled parameter and response semantics could create incompatible API,
  client, or CLI contracts. Resolve and record them before implementation;
  reverting the owning boundary's additive change is the rollback path.
- Sorting must use a deterministic tie-break without accepting unsafe
  user-provided SQL. The API design and tests must enforce the approved
  field/direction contract.
- Database-backed tests and the end-to-end service test can interfere with
  shared state or become flaky. Isolate seeded data and use bounded service
  startup/readiness/teardown in the decisive test.
- Preserve the unparameterized behavior explicitly at all three boundaries;
  do not change it as an incidental consequence of query support.

### Implementation decisions and open questions

- The public-contract questions listed above are open and gate endpoint
  implementation.
- Local implementation choices that do not change the approved public
  behavior may be resolved by the executing agent and recorded in the
  relevant subtask.

### Documentation

- Update the root README, client README, and CLI README with current supported
  behavior in the same reviewed changes as their respective implementations.
- Do not add a new documentation page or restructure documentation for this
  capability. The existing READMEs reach the relevant audiences.

### Task checklist

- [ ] Approve and record the public contract decisions in this file.
- [ ] Complete `tasks/20261105-notes-query-capability/010-api-query-endpoint.md`.
- [ ] Complete `tasks/20261105-notes-query-capability/020-client-query-parameters.md`.
- [ ] Complete `tasks/20261105-notes-query-capability/030-cli-query-options.md`.
- [ ] Run focused regression suites and confirm all three no-option behaviors.
- [ ] Confirm documentation matches shipped behavior and record completion.

### Requirement verification

- API query behavior and unparameterized compatibility: API tests through
  FastAPI `TestClient` and the real route/data layer, as detailed in `010`.
- Client forwarding and compatibility: client tests asserting the outgoing
  request and decoded response, as detailed in `020`.
- CLI capability and compatibility: CLI option-mapping tests plus the
  decisive live-service integration check through the real client, as
  detailed in `030`.
- Documentation: inspect each maintained README against the implemented
  boundary behavior.
- The decisive integration check deliberately does not substitute a fake
  client or mock transport for the client-to-service connection.

### Additional implementation verification

- Run the focused API, client, and CLI test suites after their changes. Any
  broader test run is supporting evidence, not a substitute for the
  production-path check.