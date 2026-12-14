# Codex persistent mode (Codex-parity execution mode)

Add Codex's `persistent` execution mode for OpenAI Responses models whose
Codex catalog entry lists it. Selecting it sends what Codex sends: the same
wire effort and the same developer messages, appended to persisted history so
users can see them, chosen through one execution-mode setting shared with the
ultra-mode task.

This file is a draft plan for revision. Nothing here is approved for
execution. The scope decisions in "Decisions already made" were given by the
user on December 12, 2026.

Related Task: `tasks/20261212-codex-ultra-mode-subagents.md`. The two tasks
share the execution-mode setting and the history groundwork specified below.
They refer to each other and do not depend on each other; either may be
executed alone.

## Requirements checklist

- [ ] **R1 — Wire parity while active.** With persistent mode selected for a model whose catalog entry lists `persistent`, every request of the turn is sent with `reasoning.effort: "disabled"` and with the developer messages Codex sends for that model: the `<persistent_mode>` block built from the catalog `persistent_instructions` with upstream substitutions applied, and the per-turn `<developer_instructions>` turn-budget text with its deadline line. The base developer message (`instructions`) is unchanged.
- [ ] **R2 — Transition parity.** Mode changes append exactly the items Codex appends, and earlier items stay in history: the block on first activation; nothing for the block while it is unchanged; the replacement notice followed by the new block when the catalog text changes; the removal notice when the mode is turned off.
- [ ] **R3 — Persisted and visible.** Mode messages are ordinary persisted session history: they survive reloads and history compaction the way other history does, and users see them in the terminal and in the mobile and desktop session views, identifiable as mode instructions.
- [ ] **R4 — One shared setting.** The mode is chosen with the single execution-mode setting shared with the ultra-mode task (`off`, `ultra`, `persistent`). It is offered only for models whose catalog lists it, defaults to `off`, takes precedence over the reasoning-effort setting while active, and leaves requests unchanged when `off` or when the plugin is not installed.
- [ ] **R5 — Deadline semantics.** The deadline line matches Codex for the selected model: turn start plus the catalog budget, renewed after the catalog refresh interval, rendered in Codex's timestamp format.
- [ ] **R6 — Catalog provenance.** Mode texts and budget values come from dated imported assets of the model's catalog entry (block, turn-budget instructions, deadline template, budget and refresh values), not from hardcoded copies.

## Scope

Included:

- A persistent-mode plugin for the OpenAI Responses provider.
- The persistent-mode halves of the shared setting, the shared history
  groundwork, and the shared catalog assets ("Shared contract" below).
- Rendering of mode instructions in the terminal and the React Native
  clients, and footer metadata for the active mode.
- Codex request captures used as parity fixtures.

Outside this task:

- Ultra mode, the multi-agent mode and role messages, and the subagent tool
  (owned by the related task).
- New long-running-turn infrastructure: keeping a request open for hours on
  the HTTP server, bridge, or mobile clients is a separate capability; see
  question Q3.
- Tools that the persistent text refers to but this runtime lacks (see Q2).

## Requirement questions

- **Q1 — Authentication modes.** API-key auth accepts `effort: "disabled"`
  (verified below). Should ChatGPT auth be supported too? The ChatGPT backend
  was not probed. Recommendation: support both, and hide the option for a
  backend that rejects the effort, the way Pro mode is gated.
- **Q2 — Tools named by the verbatim text.** The 6.3-Astra block and budget
  text refer to `functions.send_message_to_user_async`, `update_up_next`,
  sleep, and `clock.curr_time`; this runtime has none of them. Options:
  (a) send the text verbatim and accept that the model may call missing tools;
  (b) add minimal equivalents in a later stage; (c) edit the text, which
  breaks byte parity. Recommendation: (a) for the first stage with unknown
  tool calls answered as ordinary tool errors, and (b) as a follow-up inside
  this task if the user wants behavioral parity as well.
- **Q3 — Long-running turns.** A persistent turn may legitimately run for
  hours. The terminal and headless runs already support long tool loops; the
  HTTP server, bridge, and mobile clients have not been assessed. Which
  surfaces must support a multi-hour turn in the first delivery?
  Recommendation: terminal and headless runs first.
- **Q4 — Setting shape.** A separate execution-mode select, or the Codex-
  faithful shape where `ultra` and `persistent` appear as options of the
  reasoning-effort select? Recommendation: a separate select, because one
  key is simpler to share between two plugins and to explain in the UI.
- **Q5 — Behavior after compaction.** Codex re-renders the full mode state in
  a fresh context window (block and budget, without notices). Should this
  runtime do the same after native or local history compaction?
  Recommendation: yes; it is required for the mode to keep working.

## Decisions already made

- **D1 — Separate plugins.** Each mode is its own plugin (user, December 12,
  2026).
- **D2 — One shared setting, third plugin.** Both modes are selected through
  a single UI setting provided by a small third plugin (user, December 12,
  2026).
- **D3 — The same is sent.** Parity means the request carries what Codex
  sends. Stopping rendering without the removal message is not equivalent,
  because the agent continues the earlier pattern (user, December 12, 2026).
- **D4 — Append, and make it visible.** Mode messages are appended to history
  rather than re-rendered per request, because this system favors
  transparency and users should see what happens (user, December 12, 2026).
- **D5 — Draft first.** The plan is revised before implementation (user,
  December 12, 2026).

## Background

All file references under `codex-rs/` are in `openai/codex` at
`640a5d9e2442628656617620ff45059c2c2aacc2` (2026-12-12). `gpt-6.3-astra` and
the `persistent` level were introduced by `219674a394f68f29af6b2a10225c5bd176c9b74c`
(#67276, 2026-12-11).

### How Codex implements the mode (facts)

- **Switch.** `FeatureFlags::persistent_execution_enabled(effort)` is
  `effort == ReasoningEffort::Persistent`
  (`codex-rs/features/src/lib.rs:760`).
- **Catalog gating.** `ultra` and `persistent` are honored only when the
  model's `supported_reasoning_levels` lists them; otherwise the selection is
  replaced by the model's default level
  (`codex-rs/core/src/session/model_catalog_settings.rs:52`). Neither has an
  effort rank; they are modes, not levels above `max`.
- **Wire effort.** `ModelInfo::resolve_reasoning_effort(Persistent)` returns
  `Custom("disabled")` ("Keep 'persistent' in local settings; the Responses
  API calls it 'disabled'");
  `codex-rs/protocol/src/openai_models/reasoning_effort.rs:36`.
- **Block message.** `PersistentModeState`
  (`codex-rs/core/src/context/world_state/persistent_mode.rs`): role
  `developer`, markers `<persistent_mode>` and `</persistent_mode>`, body
  `"\n{instructions}\n"`, content kind `persistent_mode.instructions`. When
  enabled, the template is trimmed and `{{ approval_request_channel }}` is
  replaced with `" via {tool}"` when an approval-request tool exists (else
  empty) and `{{ async_message_tool }}` with the async message tool name. It
  is added to the world state at
  `codex-rs/core/src/session/world_state.rs:456`.
- **Notices.** `REPLACEMENT_NOTICE` = "These persistent-mode instructions
  replace all previously provided persistent-mode instructions." (sent as
  `"{notice}\n\n{new block}"`); `REMOVAL_NOTICE` = "The previously provided
  persistent-mode instructions no longer apply." Both are sent inside the
  same `<persistent_mode>` tags.
- **Transitions.** `codex-rs/core/src/context/world_state/persistent_mode_tests.rs::persistent_instructions_follow_mode_and_catalog_updates_without_duplicates`
  pins the sequence, with history extended by each update:

  | Mode | Catalog text | Item appended |
  |---|---|---|
  | off | — | none |
  | on | A | block A |
  | on | A | none |
  | on | B | replacement notice + block B |
  | on | empty | removal notice |
  | on | empty | none |
  | on | A | block A |
  | off | — | removal notice |
  | off | — | none |

- **Turn budget.** `PersistentTurnBudget { instructions, deadline_template,
  budget_seconds, refresh_interval_seconds }`
  (`codex-rs/protocol/src/openai_models.rs:663`): "Instructions and duration
  for one root Persistent turn". The template's `{{ deadline }}` expands to a
  UTC timestamp. The deadline is renewed "on the first model request at least
  this many seconds after the turn started or last renewed"; zero keeps it
  fixed. It renders as a `developer` message
  `<developer_instructions>{instructions}</developer_instructions>\n\n{deadline line}`,
  content kind `persistent_mode.turn_budget`
  (`persistent_mode_tests.rs::fresh_window_restores_full_instructions_with_the_renewed_deadline`).
- **Item shape and placement.** A fragment renders as one
  `ResponseItem::Message` with its role and one `input_text` part
  (`codex-rs/context-fragments/src/fragment.rs:38`, markers applied at
  `:95`). Adjacent mergeable fragments are grouped into one `developer`
  message with several text parts; non-mergeable ones are standalone items
  (`codex-rs/core/src/context_manager/updates.rs:20`). In a fresh context
  window the world-state items precede the retained conversation items
  (`codex-rs/core/src/session/mod.rs:6121`).
- **Other models.** In the current catalog the five GPT-6 and GPT-6.1
  persistent blocks (5737 chars each; the GPT-6.2 models publish none) embed
  a fixed final line "The task deadline is 2027-12-31 23:59:59 UTC." and
  refer to `clock.sleep` and `functions.send_user_message_async`. The
  6.3-Astra block carries no deadline line; its deadline comes from the
  turn-budget message.

### `gpt-6.3-astra` catalog values (facts)

- Reasoning levels `low, medium, high, xhigh, max, ultra, persistent`, default
  `low`; `multi_agent_reasoning_effort: xhigh`; `multi_agent_version: v2`.
- `persistent_instructions`: 5472 chars, sha256 `f13237bcc5…`, no
  placeholders. Imported in this repository at
  `application/python/agent_terminal_app/default_config/codex/gpt-6.3-astra/model_messages.persistent_instructions.20261211.md`.
  It opens "You are now in persistent mode for this session until explicitly
  disabled by a later developer message." and has sections Overview,
  Persistence, Follow-through, Misc, Communication.
- `persistent_turn_budget`: `budget_seconds` 86400, `refresh_interval_seconds`
  43200, `deadline_template` "The task deadline is {{ deadline }}.", and
  these 612 chars of instructions:

  ```text
  # Instructions

  Be extremely persistent. Use your 24-hour time budget fully to produce the best answer you can. Keep improving and verifying your work before submitting your final answer.

  Before ending your turn, ask yourself what you would do next if the user simply replied “keep going.” If that would meaningfully improve, complete, or verify the requested result and is within scope, do it now and reassess.

  You will be given a deadline to complete your task. Make sure to be as thorough as possible within that time budget. You can use clock.curr_time to check current time after long periods of thinking.
  ```

- `token_budget.enabled` is `false` for this model.

### API behavior (facts, probed 2026-12-12, API-key auth)

- `POST /v1/responses` with `gpt-6.3-astra` and `reasoning.effort: "disabled"`
  returns 200; the response reports `reasoning: {effort: "disabled", mode:
  "standard", context: "all_turns"}`.
- `reasoning.effort: "xhigh"` returns 200.
- ChatGPT auth was not probed. Upstream's #67276 note says Bedrock and Vertex
  lack support for the `disabled` effort.

### Repository facts

- **No `developer` role.** `MessageRole = Literal["system", "user",
  "assistant", "tool"]` (`core/python/agent_core/types.py:42`). The OpenAI
  Responses provider already passes a native `developer` role through
  (`openai_responses_provider.py:2023`). Sixteen modules reference the role
  type or enumerate the four roles, nine of them outside examples and
  evaluation harnesses.
- **History is retained verbatim.** Native history is stored in
  `session.metadata["native_messages"]` and reused as-is on the next request
  (`core/python/agent_core/core.py:2247`, written back at `:2577`);
  `rebuild_native_history` (`:1181`) reconstructs it from core messages.
- **Request-only shaping is not persisted.** `prepare_request` output goes to
  `state["request"]["messages"]`, is sent, and is never persisted
  (`core/python/agent_core/core.py:2339`). It is therefore unsuitable for
  D3.
- **System-message feature scans history.** With the prompt sent as a
  message, the feature treats the last `system` message as the compiled
  system message to update (`plugins/feature-system-message/src/feature_system_message/system_message_feature.py:1012`),
  and `_last_system_or_developer_text` returns the last `system` or
  `developer` text (`:866`). Mode messages must not be picked up by either.
- **UI rendering.** `mobile/crystal-lattice-control-rn/src/components/MessageBubble.tsx`
  renders user, system, tool, and assistant roles; there is no developer
  renderer.
- **Settings pattern.** Fast mode is the model for a settings switch: a
  config key with an enum schema and a select element
  (`openai_responses_fast_mode_extension.py:54`, `:67`), stored through
  session overrides (`patch_session_overrides` in `server.py`) and the
  frontend session-settings controller.
- **Extension discovery.** Extension, feature, and tool plugin classes are
  discovered and registered per agent
  (`core/python/agent_app/application_future.py:1098`).
- **Codex-only efforts.** `CODEX_ONLY_EFFORTS` in
  `openai_responses_codex_models.py` removes `ultra` and `persistent` from
  offered efforts and from saved raw request options; the reasoning extension
  applies it (`openai_responses_reasoning_extension.py:582`).
- **Turn driver.** A turn is `ToolLoopRunner.run` (`core/python/agent_app/tool_loop.py:600`);
  each model call is one LLM phase (`:238`). There is no turn-start hook that
  can append session messages today.
- **Capture precedent.** `plugins/claude-tools/investigation/` records real
  CLI requests as fixtures for parity checks.

## Execution plan

Status: Draft

### Design

**Shared contract (identical in both mode tasks).** The first task to
execute implements the shared pieces; the other re-verifies them. Neither
task waits for the other.

- *G1 — `developer` role.* Add `developer` to `MessageRole`. The OpenAI
  Responses provider emits a native `developer` message; every other provider
  maps it to its system-prompt message. The system-message feature ignores
  tagged mode items: only the leading system message is the compiled system
  message, and `_last_system_or_developer_text` skips messages that carry a
  mode marker. Terminal and React Native clients render `developer` messages
  as collapsed "Mode instructions" blocks with the tag name as the label.
- *G2 — turn-start hook.* A hook in `ToolLoopRunner.run`, run once before the
  first LLM phase of a turn, hands registered plugins the session history and
  the effective config and lets them append messages to the session. Appended
  messages are persisted and converted like any other history.
- *G3 — catalog assets and resolver.* Dated assets per model for the mode
  texts under `default_config/codex/<model>/` with reference copies, numeric
  values in the Codex models snapshot, config rows that point at the files,
  and `resolve_codex_effort(model, mode)` mirroring upstream
  `resolve_reasoning_effort`. `CODEX_ONLY_EFFORTS` keeps stripping verbatim
  values.
- *Settings plugin.* One `FeaturePlugin` exposing only the setting: key
  `codex_execution_mode`, enum `off`, `ultra`, `persistent`, default `off`,
  `required_tags` `["openai_responses"]`. Its select lists `ultra` only when
  the catalog lists `ultra` for the model and `persistent` only when it lists
  `persistent`. While a mode is active the reasoning-effort select is hidden.
  Mode plugins read the key from config; an unknown or unsupported value
  behaves as `off`.

**Persistent-mode plugin.** A `ProviderExtensionPlugin` with priority above
the reasoning extension (50) and Fast mode (55):

- *Gating.* Active when `codex_execution_mode == "persistent"` and the model's
  catalog lists `persistent`.
- *Wire.* `initialize_request` sets `request_options.reasoning.effort` to the
  resolved value (`disabled`) and records the active mode in state.
- *Planner.* Through G2, a pure function of (history, mode, catalog assets,
  now) returns the messages to append: the block transition from the table
  above, found by scanning history for the last item inside the
  `<persistent_mode>` markers, and the budget message for a new turn. A turn
  is identified by the user message that starts it. The budget message
  carries `turn_id` and `deadline` in metadata, so later LLM phases of the
  same turn append nothing unless a renewal is due. After compaction, with
  the mode on and no live block in history, the planner appends the block and
  the budget again without a notice (Q5).
- *Reporting.* `finalize` attaches `metadata.openai_responses_persistent_mode
  = {active, deadline}` to assistant messages and contributes a footer.

**Verification strategy.** Unit tests mirror the upstream transition test
case for case. Integration tests run several turns on the fake provider and
assert the persisted native history item by item, including a session reload.
Parity fixtures are real Codex requests captured for the same transitions and
compared on role, markers, text, and order.

### Steps

1. Resolve Q1 to Q5 and record the answers in this file.
2. Capture Codex requests for `gpt-6.3-astra`: persistent off, on, a second
   turn while on, and off again. Confirm from the captures the item placement
   in incremental turns, the deadline timestamp format, and the tool-name
   substitutions. Store the fixtures with the plugin.
3. Implement G1, G2, and G3, with tests for each provider's role mapping and
   for the system-message feature ignoring mode items.
4. Implement the settings plugin per the shared contract, with tests for
   option gating and default.
5. Implement the persistent-mode plugin and planner. Tests: transition table,
   unchanged catalog text, changed catalog text, deadline and renewal,
   catalog gating, `off` leaving requests unchanged.
6. Render mode messages in the terminal and the React Native clients; add the
   mode footer.
7. Update documentation listed below.
8. Run the plugin and application suites, the hosted slice for the `disabled`
   effort, and, if Q1 includes ChatGPT auth, the saved-login slice.

### Implementation decisions and open questions

- **Placement of mode items in incremental turns.** Captures from step 2
  decide whether a transition item goes before the turn's user message or at
  the end of history. Recommendation: follow the captures exactly.
- **Where budget values live.** Recommendation: texts as dated files, numbers
  in the snapshot, one config mixin (`codex_mode_messages`) with rows per
  model. Alternative: everything in the snapshot. Texts stay files to keep the
  instruction-asset protocol.
- **Turn identity and timestamps.** Recommendation: store `turn_id` and
  `deadline` on the appended budget message and derive the current turn from
  history, so no in-memory state is needed and reloads are exact.
- **Timestamp format.** Not yet verified upstream; step 2 records it.
- **Compaction interplay.** Native and local compaction decide which items
  are retained. Recommendation: mode items are always retained; if a
  compaction drops them, the planner re-emits them per Q5.
- **Effort precedence.** The mode sets `effort` after the reasoning extension
  wrote one. `reasoning_summary` and `reasoning_context` remain as
  configured; whether `context` is meaningful with `disabled` is unverified.

### Documentation

- `plugins/openai_responses/docs/development/reasoning-controls.md`: persistent
  mode section (setting, wire values, messages, transitions).
- `plugins/openai_responses/docs/development/model-update.md`: new asset
  kinds and the resolver in the model-update runbook.
- `application/python/agent_terminal_app/default_config/codex/README.md`:
  import records for the turn-budget assets.
- `application/python/docs/configuration.md`: the execution-mode setting.
- `plugins/openai_responses/docs/development/specifications/codex-persistent-mode/`
  (`index.md`, `requirements.md`) once behavior is settled.
- Mobile and desktop documentation for the mode-instruction rendering.

### Task checklist

- [ ] Resolve Q1 to Q5
- [ ] Capture Codex parity fixtures for the four transitions
- [ ] G1: `developer` role, provider mappings, system-message feature guard, UI renderers
- [ ] G2: turn-start hook in the tool loop
- [ ] G3: dated assets, snapshot values, config rows, effort resolver
- [ ] Settings plugin per the shared contract
- [ ] Persistent-mode plugin: gating, wire effort, planner, footer
- [ ] Terminal and client rendering of mode instructions
- [ ] Documentation
- [ ] Verification slices

### Requirement verification

- **R1** — an integration test over several turns asserts the recorded
  request items (role, markers, text, order) and `reasoning.effort` equal the
  captured Codex fixtures for the same model.
- **R2** — unit tests run the nine-row upstream transition sequence and
  assert the appended items; an integration test reloads the session between
  turns and asserts history is unchanged.
- **R3** — an application test appends mode messages, persists, reloads, and
  compacts a session, then asserts the items are present; a component test
  per client asserts the renderer output for a `developer` message.
- **R4** — unit tests for option gating per catalog, default, precedence over
  the effort setting, and unchanged requests when `off` or uninstalled.
- **R5** — unit tests for deadline computation and renewal against fixed
  clock values, and the timestamp format from the captures.
- **R6** — selection tests assert each text equals its dated asset file.

### Additional implementation verification

- Hosted request with `effort: "disabled"` through the production provider
  path on the default transport, asserting the reported effort.
- If Q1 includes ChatGPT auth: one saved-login request with the mode active.
- The system-message feature's existing suites pass unchanged with mode
  messages present in history.
