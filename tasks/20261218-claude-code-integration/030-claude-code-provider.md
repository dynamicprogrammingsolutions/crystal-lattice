# Run Claude Code directly through a Crystal Lattice provider plugin

Parent Task: tasks/20261218-claude-code-integration/000-main.md

Depends On: tasks/20261218-claude-code-integration/010-message-mutation-lifecycle.md

Make Claude Code selectable as a provider using the existing request pipeline. Claude Code runs the agent turn and owns its native conversation. This task owns CL-3 and the provider's portion of CL-4.

## Requirements checklist

- [ ] **P-1** A configured provider plugin runs the actual Claude Code executable through Crystal Lattice, independently of the importer and existing Anthropic API provider, with no `agent_core` changes.
- [ ] **P-2** Users can start a conversation, stream responses, interrupt execution and resume the same native conversation after restarting Crystal Lattice.
- [ ] **P-3** Claude Code executes its tools. Crystal Lattice does not execute those calls again.
- [ ] **P-4** Supported session operations preserve agreement between visible history and native continuation. A fork continues independently from the selected point. A local change must not silently continue outdated native history.

## Goal and open requirement questions

Keep ordinary Crystal Lattice controls where the approved operation can be honored. Resolve the following before assigning their detailed acceptance criteria.

- Which edits and deletions must work in the first delivery? Does editing mean preserving later messages or regenerating from the edited prompt? What response should users get for unsupported mutations or unsafe boundaries within a tool interaction?
- Should removing a Crystal Lattice session also permanently delete its native transcript? Does the answer depend on who created it? A destructive operation needs explicit scope.
- How should externally changed or missing native history affect continuation? Is attaching a pre-existing native session required in addition to resuming sessions started here?
- Which tool activity, permission requests and interactive questions should users see and answer? Which authentication and executable configurations must be supported?

## References

### Start here

1. `tasks/20261218-claude-code-integration/000-main.md` defines the parent scope, earlier experiments and independent plugin boundary. Execution remains unapproved.
2. `tasks/20261218-claude-code-integration/010-message-mutation-lifecycle.md` owns the generic mutation contract. Use its delivered behavior alongside existing fork and request actions.
3. `plugins/AGENTS.md`, `plugins/docs/index.md`, `plugins/docs/provider-plugins.md` and `plugins/docs/provider-implementation-standard/index.md` define package, streaming, conversion, cancellation and verification expectations. `plugins/docs/actions.md` covers companion actions and lifecycle results.
4. `core/python/agent_core/types.py` (`ProviderPlugin`), `core/python/agent_app/application_future.py` (`send_request`, `fork_session`, `delete_session`) and `core/python/agent_app/tool_loop.py` define request ownership, persistence and dispatch. Trace pending history and fresh provider results separately.
5. [Claude Agent SDK for Python](https://code.claude.com/docs/en/agent-sdk/python), [sessions](https://code.claude.com/docs/en/agent-sdk/sessions) and [permissions](https://code.claude.com/docs/en/agent-sdk/permissions) cover native controls. Check the installed SDK and executable versions against these evolving interfaces.
6. [Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview) and [Anthropic's plan guidance](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) distinguish executable authentication from third-party credential handling. Recheck supported use and distribution before making account or billing claims. No credential extraction was tested or authorized.

### Other implementations for comparison

- [Zed's Claude Agent integration](https://zed.dev/acp/agent/claude-agent) uses ACP. The [adapter's rewind design](https://github.com/agentclientprotocol/claude-agent-acp/blob/main/docs/session-rewind.md) describes retaining a continuation point across processes.
- [JetBrains](https://blog.jetbrains.com/ai/2025/09/introducing-claude-agent-in-jetbrains-ides/) describes an SDK integration with IDE tools through MCP.
- [Vibe Kanban's executor](https://github.com/BloopAI/vibe-kanban/blob/main/crates/executors/src/executors/claude.rs) uses a subprocess, structured streams and message UUIDs. These are implementation references. Adding ACP or an MCP server is outside scope.

## Findings

A temporary provider ran through `AgentApplication.send_request` with a real Claude Code subprocess and a local simulated model. Two streamed turns produced two provider invocations. Claude Code received a synthetic write request, the SDK permission callback denied it, no file was created and Crystal dispatched no tool. After a session reload the second request included the first turn. Explicit `from_native_messages` conversion preserved the Claude session ID in the common representation. This did not verify an application restart, cancellation, allowed tool execution or live credentials.

| Operation | Evidence and limitation |
|---|---|
| Start and resume | The SDK returned a native ID. Resuming by ID preserved the earlier prompt. |
| Copy or fork at a message | `fork_session` copied the inclusive prefix under a new ID and regenerated message UUIDs. The original stayed unchanged. Crystal's own fork copies metadata, so blindly retaining the native binding risks continuing the parent. |
| Tail removal or edit and regenerate | `resume_session_at` retained the selected prefix on the next prompt. A same-ID replacement survived another process resume. `resume_drops_turn` rejected a stale single-turn target before a model request. It is not a general multi-turn deletion guard. |
| In-place historical edit or middle deletion retaining later turns | No equivalent public SDK operation was identified. A local edit alone leaves native context unchanged. |
| Whole-session deletion | SDK `delete_session` removed a synthetic fork. Crystal's `session_delete_prepare` runs before local deletion. The two stores have no shared transaction. |
| Erasure | Rewound text remained in raw JSONL and a later full copy even when absent from subsequent model context. Conversation rewind also does not restore files. |

## Execution plan
Status: Draft

Use one provider invocation for one complete Claude turn. The provider converts request and response data, streams deltas and associates cancellation with the active request. On native resume, send only the new input with the correct session identity. Preserve sufficient correspondence between Crystal messages and native UUIDs across save, reload and conversion. Keep completed Claude activity out of pending calls and executable `metadata.tool_calls` in provider finals. The generic loop inspects both places.

Use companion actions within the provider package for session operations. `session_fork` supplies the original, proposed child and selected index. Resolve a valid native boundary, obtain a distinct native child and rebuild its UUID mapping. Use the approved mutation lifecycle and `request_prepare` to reconcile approved changes with what the next turn will see. Check failures across local persistence and native operations, including changes made between selection and continuation.

### Implementation decisions and open questions

- The Python SDK with `cli_path` worked in the probe. Confirm executable selection, compatibility, authentication, permission handling and distribution boundaries. Let the executable handle its supported authentication. Do not copy login tokens into session metadata or logs.
- Decide where the native binding and message correspondence live and how they survive native-history rebuilds, snapshots and interrupted writes. A visible message index alone cannot identify a native entry after a fork.
- For approved truncations, a pending resume point defers native changes until send. An immediate native fork isolates the source but changes identity. Decide across restart, failure and externally modified history. Regeneration discards subsequent context and cannot silently substitute for an in-place edit. No raw transcript rewriting or destructive deletion policy is assumed.

### Documentation

The provider package README should cover configuration, authentication prerequisites, direct execution, tool permissions and supported session operations. Document UUID mapping, cancellation and native continuation constraints with the provider. Distinguish rewind from permanent deletion. Shared trigger documentation belongs to 010.

### Task checklist

- [ ] Resolve the scope and material decisions, confirm 010's delivered contract and obtain execution approval.
- [ ] Package the provider and connect streaming, cancellation, permission handling and native continuation to the existing request path.
- [ ] Implement the approved session operations and guard against mismatched or stale continuation.
- [ ] Run integrated checks, update package documentation and report evidence to the parent.

### Requirement verification

**Direct turn check (P-1–P-3).** Configure the packaged plugin without the importer or Anthropic API provider. Send through the normal application request coordinator, the actual plugin and an actual Claude Code executable with isolated native storage. Use a local model endpoint to elicit streaming and an observable harmless tool. Confirm one native execution and zero Crystal redispatches. Exercise denial and request-ID cancellation during an active turn. Restart the application, resume and inspect the next model request for the original context and a single new prompt. Record tested versions. A model simulator cannot establish live authentication or billing.

**Native history check (P-4).** Use the real Crystal fork action on a multi-turn session and continue both branches through the executable. Verify distinct native IDs, correct prefix, independent subsequent turns and unchanged parent history after the child runs. Exercise each approved edit and deletion from its real entry point, restart and compare visible history with the request actually received by the model endpoint. For approved rejection cases, confirm the absence of an unintended native change or stale request. Use only disposable sources for destructive checks.
