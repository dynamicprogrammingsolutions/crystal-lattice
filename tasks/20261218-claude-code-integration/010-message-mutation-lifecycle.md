# Customize message edits and deletions through application actions

Parent Task: tasks/20261218-claude-code-integration/000-main.md

Give application plugin authors an explicit opportunity to inspect and influence an edit or deletion while the original conversation and user intent are still available. This independent platform capability owns CL-1 and the generic portion of CL-4.

## Requirements checklist

- [ ] **M-1** A lifecycle-triggered application action can distinguish a message edit from a deletion and inspect the original session, proposed state and affected messages.
- [ ] **M-2** A participating plugin can accept, reject or transform either operation before persistence. A rejected mutation leaves stored history unchanged. Successful results, events and active session state agree with persisted history.
- [ ] **M-3** Existing HTTP, terminal and session action paths honor the same customization where each operation exists. Preserve existing behavior without a participating plugin, including applicable snapshot and concurrency protections.
- [ ] **M-4** The extension is provider-independent and leaves `agent_core` conversation operations unchanged.

## Goal and scope

Expose intent where the application coordinates mutations. Existing fork and whole-session deletion triggers remain available. Claude-specific rules belong to the consumer plugins. No new snapshot restoration behavior is requested.

## References

### Start here

1. `tasks/20261218-claude-code-integration/000-main.md` defines the parent scope, ownership and two independent consumers. This task must be usable without either consumer.
2. `core/python/AGENTS.md`, `core/python/README.md`, `core/python/docs/index.md` and `core/python/docs/development/index.md` separate application orchestration from the engine. `core/python/agent_app/application_future.py` owns `run_session_lifecycle`, `fork_session` and `save_session`.
3. `plugins/docs/actions.md`, `plugins/docs/application-plugins.md` and `core/python/agent_app/app_context.py` describe triggers, context and action results. Existing `session_save_prepare` applies to many kinds of saves.
4. `application/python/AGENTS.md`, `application/python/README.md`, `application/python/docs/index.md` and `application/python/agent_terminal_app/AGENTS.md` cover the callers. Trace `server.py` and `terminal_app.py` in that last directory, plus `plugins/session-actions-app/src/session_actions_app/__init__.py`. The plugin has its own deletion path and snapshot handling.
5. `core/python/tests/test_application_session_lifecycles.py`, `application/python/docs/session-snapshots.md` and `plugins/session-actions-app/README.md` establish existing conventions. Automatic deletion snapshots are specific to the documented action path.

## Findings

`AgentApplication.fork_session` calls the engine and then sends `original_session` and `fork_upto_index` with the proposed child to `session_fork`. Whole-session deletion invokes `session_delete_prepare`. Editing and deleting messages call `modify_message` or `slice_session` directly from multiple callers before saving.

A temporary application action rejected edits and deletions at `session_save_prepare`, leaving the persisted session intact. That trigger lacked the original session and operation details. Comparing against storage would also have to distinguish normal saves, checkpoints and restores. Several callers ignore the value returned by `save_session` and publish or cache their earlier proposal. The deletion action creates a provisional snapshot and cleans it up on save failure. A new rejection point must preserve that behavior.

## Execution plan
Status: Draft

Follow an edit and a deletion from each caller through the existing lock, immutable core operation, application action chain, save and client-visible result. Keep the original value available through validation. Give the lifecycle a single application-owned invocation per mutation. Use the actual persisted result wherever callers publish events or retain state. Keep generic save preparation for its existing consumers.

### Implementation decisions and open questions

- Proposed public contract for review — `message_modify_prepare` and `messages_delete_prepare`, with the proposal as `session`, `original_session` and a normalized `message_index` or `deleted_indices`. Two triggers simplify subscriptions. One trigger carrying an operation would reduce the number of names. Settle names, payload, rejection reporting and action ordering before publishing the contract.
- Proposed ownership — shared `AgentApplication` mutation methods following `fork_session` would reduce drift between callers. Confirm the boundary and preserve caller-specific validation, locking and snapshot responsibilities.
- Decide how far transformations may change the affected range and how clients learn of broader changes. An indexed event describing only the original proposal can leave clients stale. Agree on the permitted scope and event behavior before implementation.

### Documentation

Update `plugins/docs/actions.md` and `plugins/docs/application-plugins.md` for plugin authors. Document the approved lifecycle, inputs, return values, failure behavior and interaction with saving. Update affected application event guidance in `core/python/docs/events.md` and the session action README where contracts change. The existing Sessions menu specification concerns presentation and action identity.

### Task checklist

- [ ] Resolve the public contract and obtain execution approval.
- [ ] Connect the approved lifecycle to every caller while preserving current mutation protections.
- [ ] Make persisted, returned, cached and published state agree. Cover failure and no-plugin cases.
- [ ] Update author guidance, run the checks and report evidence to the parent.

### Requirement verification

**Mutation consistency check (M-1–M-3).** Register a real application plugin in a temporary configured application backed by the filesystem store. Exercise the FastAPI edit and deletion routes, the terminal edit and deletion commands, and the registered `session_actions` plugin’s `delete_messages` action. For each applicable path, inspect the context received once, accept, reject and apply an approved transformation. Compare a fresh load with returned or active state and consumed events. Verify no false success on rejection, provisional snapshot cleanup and retained successful snapshots on the action path. Exercise explicit indices, ranges and last-count selection where supported.

**Compatibility check (M-3–M-4).** Repeat representative operations with no participating plugin and with no Claude packages. Check existing locking, read-only views, native history and event behavior. Review the diff for unchanged `agent_core` and absence of provider-specific policy.
