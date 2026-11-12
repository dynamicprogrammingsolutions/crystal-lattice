# 030 — CLI: query support and production-path proof

Expose the notes-query capability through `notes list` and prove the real
CLI-to-service path through the production `NotesClient`.

Parent Task: tasks/20261102-notes-query-capability/000-main.md
Depends On: tasks/20261102-notes-query-capability/020-client-query-support.md

## Requirements checklist

- [ ] The CLI exposes the query options supported by the completed API and
      client contract.
- [ ] Running the list command without query options preserves today's
      output and behavior.
- [ ] An automated check exercises the real CLI, production client, and
      running notes service together and proves a query result.
- [ ] `apps/notes_cli/README.md` documents the supported command options.

## Questions and decisions

- CLI flag spelling and local validation depend on the contract delivered by
  010 and the client interface delivered by 020; do not decide them before
  those tasks complete.
- Select the automated real-service test harness during implementation. The
  check must not use the injected fake-client seam or bypass the production
  HTTP path.

## Supporting details

- `apps/notes_cli/cli.py` defines `main(argv=None, client=None)`, a `list`
  subcommand, and output in `id: title` format.
- The injected `client` parameter is useful for unit tests but is not
  acceptable for the decisive production-path check.
- The CLI README currently documents only the unparameterized `notes list`
  command.

## Implementation plan

Status: Draft

**Design:** Add CLI arguments corresponding to the finalized client/API
contract, pass them through the production client, and preserve current
flagless output. Add an automated end-to-end check that invokes the real CLI
against a real running notes service through the production client and HTTP
transport.

**Order logic:** 010 establishes the API contract and 020 makes it available
through the client; both block this task. Implement and test CLI parsing
afterward, then prove the integrated path and update CLI documentation. The
end-to-end check is the final acceptance evidence because unit tests with a
fake client cannot prove the production connection.

**Risks and way back:** A test that uses the CLI's client injection seam
could falsely appear to prove the required service path; keep the decisive
check on real processes/components. Added flags can alter existing output or
requests; pin the flagless behavior. Revert the CLI options and their tests
to roll back this boundary.

### Implementation decisions and open questions

- Do not fix flag names or local validation until the 010 API contract is
  decided and the 020 client interface is implemented.
- The decisive check uses the production CLI and client against a real
  service. Choose a reliable automated harness; do not downgrade to separate
  mocked tests if process setup is inconvenient.

### Documentation

Update `apps/notes_cli/README.md` with the finalized flags and a representative
command example. Keep the flagless command description accurate.

### Task checklist

- [ ] Confirm 020 and its API dependency are complete.
- [ ] Add tests for query options and unchanged flagless output.
- [ ] Implement CLI options and client pass-through for the confirmed
      contract.
- [ ] Add the decisive automated real CLI-to-service integration check.
- [ ] Update `apps/notes_cli/README.md`.
- [ ] Run the CLI suite, including the integration check, and record results.

### Requirement verification

- End-to-end query capability: run an automated check with the real CLI and
  production `NotesClient` against a real notes service, asserting the
  queried result. No fake substitutes for the client or service on this
  path.
- CLI compatibility and parsing: focused CLI tests verify supported
  arguments and unchanged flagless output; they do not replace the
  end-to-end check.
- Documentation: the CLI README matches the confirmed command interface and
  integration-tested behavior.
- Not covered: unrelated deployment environments and consumers outside the
  shipped CLI/client/service path.
