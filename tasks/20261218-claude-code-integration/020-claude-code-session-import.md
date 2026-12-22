# Import Claude Code conversations into independent Crystal Lattice sessions

Parent Task: tasks/20261218-claude-code-integration/000-main.md

Depends On: tasks/20261218-claude-code-integration/010-message-mutation-lifecycle.md

Build an importer plugin for users who want to work with an existing Claude Code conversation under a Crystal Lattice agent. This owns CL-2 and the importer's portion of CL-4.

## Requirements checklist

- [ ] **I-1** Users can discover and select an existing Claude Code session and obtain an independent, persisted Crystal Lattice session. Import leaves the source unchanged.
- [ ] **I-2** Preserve supported conversation content and order, including tool calls, arguments, corresponding results and error status, including parallel interactions.
- [ ] **I-3** Users can continue and perform ordinary supported session operations on the copy. Historical tool calls must not execute unintentionally, including after a fork, edit or deletion.
- [ ] **I-4** Deliver the importer as a plugin usable without the direct Claude Code provider or changes to `agent_core`.

## Goal and open requirement questions

The copy belongs to Crystal Lattice. Native continuation through Claude Code is a separate workflow. Resolve before finalizing acceptance criteria.

- Which destination agents must support continuation? The existing Anthropic provider is the verified starting point. Other providers may need different representations.
- What fidelity is required for subagents, compaction, reasoning and signatures, attachments, and non-conversation records?
- What should users see or be allowed to do with incomplete tool interactions, including a fork or deletion that separates a call and its result? Preventing accidental execution is required. The user-facing response remains open.

## References

### Start here

1. `tasks/20261218-claude-code-integration/000-main.md` gives the parent requirements, experimental baseline and approval boundary. Independent import needs no live provider plugin.
2. `tasks/20261218-claude-code-integration/010-message-mutation-lifecycle.md` owns the shared edit and deletion contract. Use its delivered contract for integrity checks. Its draft trigger names are proposals.
3. `plugins/AGENTS.md`, `plugins/docs/index.md`, `plugins/docs/application-plugins.md` and `plugins/docs/actions.md` cover packaging, user-invoked actions, lifecycle actions and persistence. Distinguish application action results from native history returned by a provider extension or feature action.
4. [Python Agent SDK reference](https://code.claude.com/docs/en/agent-sdk/python) covers `list_sessions`, `get_session_messages` and subagent readers. [Session storage](https://code.claude.com/docs/en/agent-sdk/session-storage) describes native storage. `import_session_to_store` copies Claude records into an SDK store and does not create a Crystal Lattice session.
5. `core/python/agent_core/core.py` covers `import_session`, `execute_session_action`, native reconstruction and slicing. `core/python/agent_app/tool_loop.py` covers pending calls. Inspect both before choosing a representation.
6. `plugins/anthropic-compatible/src/anthropic_plugins/provider.py`, `tools_extension.py` in the same directory and `plugins/anthropic-compatible/docs/development/specifications/anthropic-provider/requirements.md` (ANTH-005) describe the existing provider's preservation contract. [Anthropic tool-result rules](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) constrain continuation through that provider.

## Findings

- `AgentCore.import_session` reads Crystal Lattice JSON. The SDK's conversation reader follows the active conversation. Native transcripts may also contain discarded branches. A Claude `user` record can carry tool results.
- A feasibility probe using only display conversion and reconstruction lost an assistant `tool_use` block and a result's `is_error`. A session action returning native messages let the existing core rebuild messages, indices and integrity data. After save and reload, a local HTTP receiver saw the original calls, inputs, IDs, results and error flags from the real Anthropic provider. This checked the outgoing request only.
- `AnthropicToolsExtension` recognizes one result block as a tool message. A combined result message with two blocks appeared as a user message. Separating pure result blocks into consecutive native user records produced two tool messages and the provider recombined them on send. Preserve any accompanying text or other blocks when handling mixed content.
- With a harmless registered calculator, a completed pair stayed historical. Forking just after the call replayed it on continuation without a new prompt. Any later tool, user or assistant message suppresses pending-call detection, even if only one parallel result exists. Deleting a middle result allowed a broken pair into the outgoing payload. A `request_prepare` action blocked continuation before dispatch in the probe. Check IDs and grouping independently of the loop's pending-call heuristic.

## Execution plan
Status: Draft

Use plugin-contributed application actions to discover, select and create a copy through existing session services. Read the selected conversation and adapt its ordered blocks for each approved destination. Let the destination's supported conversion path build the display and continuation history together. Keep the original transcript outside the copy's mutation path. Validate historical tool groups at import and where session changes or continuation can expose incomplete calls. Use the existing fork and request triggers and the delivered 010 contract.

### Implementation decisions and open questions

- Decide the supported selection surface and project access boundary, including which local sessions a connected client may discover. Avoid exposing unrelated transcript data.
- For Anthropic, consider a session action supplied by the importer package to preserve native content. A display-only reconstruction is simpler but lost information in the probe. Decide how to retain necessary source identifiers and handle mixed blocks after settling fidelity and destination scope.
- For incomplete interactions, preventing continuation preserves the evidence. Restricting the operation that splits the pair prevents invalid history earlier. Choose the user-visible policy with the user before coding it.

### Documentation

The new importer package README should explain discovery, selection, the independent copy, supported destinations, fidelity and handling of incomplete tool history. Document conversion constraints with the plugin. Reference ANTH-005 for existing provider behavior without broadening that provider's promises.

### Task checklist

- [ ] Resolve outstanding scope and design questions, review the delivered lifecycle contract and obtain execution approval.
- [ ] Package the application actions and conversion support, then connect selection to persistence and opening the copy.
- [ ] Preserve supported content and guard historical interactions through session changes and continuation.
- [ ] Verify the integrated paths, document supported behavior and report evidence to the parent.

### Requirement verification

**Import and continuation check (I-1–I-4).** With the direct provider absent, discover a disposable Claude Code conversation through the registered importer. Invoke its selection action, reopen the saved copy in a fresh application and continue through each approved destination's real provider. Capture the outgoing request at the transport boundary and compare supported content, ordering, parallel IDs, arguments, results and error flags against the source. Verify the source stays byte-identical through import and subsequent independent mutations. Demonstrate fork, edit and deletion on valid history.

**Historical tool check (I-2–I-3).** Run the same path with an observable harmless tool. Cover a completed pair, interrupted tail, partial parallel results, fork after a call and deletion of a middle result. Check zero accidental executions, including continuation without a new prompt. Verify the approved handling of each incomplete group and inspect requests that actually leave the provider. Keep tests for unresolved policies out until decided.
