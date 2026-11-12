# 030 — CLI: query support and production-path proof

Expose the notes-query capability through `notes list` and prove the real
CLI-to-service path through the production `NotesClient`.

Parent Task: tasks/20261102-notes-query-capability-3/000-main.md
Depends On: tasks/20261102-notes-query-capability-3/020-client-query-support.md

## Requirements checklist

- [ ] The CLI exposes query options supported by the completed API and client
      contract.
- [ ] Listing without query options preserves today's output and behavior.
- [ ] An automated check exercises the real CLI, production client, and
      running notes service together and proves a query result.
- [ ] `apps/notes_cli/README.md` documents the supported command options.

## Questions and decisions

- CLI flag spelling and local validation depend on the contracts delivered by
  010 and 020; do not decide these before those tasks complete.
- Select an automated real-service harness during implementation. The decisive
  check must not use the injected fake-client seam or bypass production HTTP.

## Supporting details

- `apps/notes_cli/cli.py` defines `main(argv=None, client=None)`, a `list`
  subcommand, and `id: title` output.
- The injected `client` is useful for unit tests but is not acceptable for the
  decisive production-path check.
- The CLI README currently documents only unparameterized `notes list`.

## Implementation plan

Status: Draft

**Design:** Add CLI arguments matching the finalized API/client contract,
pass them through the production client, and preserve flagless output. Add an
automated check invoking the real CLI against a real service through the
production client and HTTP transport.

**Order logic:** 010 establishes the API contract and 020 exposes it through
the client; both block this task. Implement CLI parsing afterward, then prove
the integrated path and update CLI documentation. The integration check is
decisive because mocked unit tests cannot prove the production connection.

**Risks and way back:** A test using the injected fake client could falsely
claim the required path; keep the decisive check on real components. Pin
flagless behavior. Revert CLI options and related tests to roll back this
boundary.

### Implementation decisions and open questions

- Do not fix CLI flag names or validation until 010 and 020 are complete.
- Choose a reliable automated harness that runs the real CLI and client
  against a real service; do not downgrade to mocked tests for convenience.

### Documentation

Update `apps/notes_cli/README.md` with finalized flags and a representative
command. Keep the flagless command description accurate.

### Task checklist

- [ ] Confirm 020 and its API dependency are complete.
- [ ] Test query options and unchanged flagless output.
- [ ] Implement CLI options and client pass-through for the confirmed
      contract.
- [ ] Add the decisive automated real CLI-to-service integration check.
- [ ] Update the CLI README.
- [ ] Run CLI tests, including integration, and record results.

### Requirement verification

- An automated check runs the real CLI and production `NotesClient` against a
  real notes service and asserts a queried result. No fake client or service
  substitutes for this path.
- Focused CLI tests verify parsing and unchanged flagless output; they do not
  replace the integration check.
- The CLI README matches the confirmed interface and tested behavior.
- Unrelated deployment environments and consumers outside this path are not
  covered.