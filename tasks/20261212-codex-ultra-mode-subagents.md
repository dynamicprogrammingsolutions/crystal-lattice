# Codex ultra mode with a subagent tool (Codex-parity execution mode)

Add Codex's `ultra` execution mode for OpenAI Responses models whose Codex
catalog entry lists it. Selecting it sends what Codex sends (the resolved wire
effort and the multi-agent developer messages) and gives the model a focused
subagent tool built on the existing Crystal Lattice runtime, so proactive
delegation works instead of only being described.

This file is a draft plan for revision. Nothing here is approved for
execution. The scope decisions in "Decisions already made" were given by the
user on December 12, 2026.

Related Task: `tasks/20261212-codex-persistent-mode.md`. The two tasks share
the execution-mode setting and the history groundwork specified below. They
refer to each other and do not depend on each other; either may be executed
alone.

## Requirements checklist

- [ ] **R1 — Wire parity while active.** With ultra mode selected for a model whose catalog entry lists `ultra`, each request is sent with the effort Codex resolves for it (the model's `multi_agent_reasoning_effort` when that is a listed effort, otherwise `max`, otherwise the highest listed effort, otherwise `medium`) and with the developer messages Codex sends: the `<multi_agent_mode>` item carrying the proactive-delegation text (the catalog text, or Codex's bundled text when the catalog publishes none), and the `<multi_agent_role>` root item when the subagent tools are enabled, including the concurrency guidance with a value the tool enforces. The base developer message (`instructions`) is unchanged.
- [ ] **R2 — Transition parity.** When the mode is switched off while the subagent tools are enabled, the explicit-request-only text is appended inside `<multi_agent_mode>`, and earlier items stay in history.
- [ ] **R3 — Subagent tool.** The model can start child runs on the existing runtime through a focused tool, using a subset of the runtime's existing delegation features. A child receives the selected agent's own configured system or developer message and a self-contained task, which is the existing delegation contract; the child's result returns to the parent.
- [ ] **R4 — Linked and visible children.** A child session records its parent and can be found from the parent; child progress and results are visible to users in the terminal and the client session views.
- [ ] **R5 — Real concurrency limit.** The limit stated in the root message is enforced: no more than that many agents, including the parent, run at once.
- [ ] **R6 — Persisted and visible mode messages.** The multi-agent mode and role messages are ordinary persisted session history and are shown to users, identifiable as mode instructions.
- [ ] **R7 — One shared setting.** The mode is chosen with the single execution-mode setting shared with the persistent-mode task (`off`, `ultra`, `persistent`). It is offered only for models whose catalog lists it, defaults to `off`, takes precedence over the reasoning-effort setting while active, and leaves requests unchanged when `off` or when the plugin is not installed.
- [ ] **R8 — Catalog provenance.** Mode and role texts come from dated imported assets of the model's catalog entry, with Codex's bundled texts as the documented fallback, not from hardcoded copies.

## Scope

Included:

- An ultra-mode plugin for the OpenAI Responses provider.
- A subagent tool plugin wrapping the existing runtime run API.
- The ultra-mode halves of the shared setting, the shared history
  groundwork, and the shared catalog assets ("Shared contract" below).
- Parent-child session linkage and the presentation of child sessions.
- Codex request captures used as parity fixtures.

Outside this task:

- Persistent mode (owned by the related task).
- New runtime capabilities that the current run API lacks and that the subset
  in Q1 excludes, such as mid-run input to a running child, forking the
  parent's conversation into a child, detached lifetime, and cross-process
  recovery.
- Re-implementing Codex's multi-agent v2 "code mode" tool surface; this task
  exposes direct tool calls only.

## Requirement questions

- **Q1 — Feature subset of the tool.** Candidates: spawn a child; wait for
  one or all children; follow up on a finished child; cancel a child; list
  children; send input to a running child; fork the parent's conversation
  into the child; keep children alive independently of the parent process;
  resume children after a restart. Recommendation for the first delivery:
  spawn, wait, follow-up on a finished child, cancel, and list. Mid-run input
  is excluded because the runtime allows one active request per session.
  Fork, detached lifetime, and recovery are excluded as new runtime
  capabilities.
- **Q2 — `fork_turns` in the verbatim text.** Codex's root and subagent texts
  describe `fork_turns` (a child can see the parent's conversation). If Q1
  excludes forking, the verbatim text describes an unsupported option.
  Options: keep byte parity and reject the parameter with a clear tool error,
  or adjust the text. Recommendation: keep byte parity in the first delivery.
- **Q3 — Child agent and model.** Which agent runs a child, and may the
  model or effort be overridden? Recommendation: the parent's agent by
  default, with optional `model` and `reasoning_effort` overrides through the
  runtime's request-scoped `overrides`.
- **Q4 — Child persistence.** Persisted child sessions are visible and can be
  followed up; ephemeral ones are not stored. Recommendation: persisted by
  default, ephemeral on request.
- **Q5 — Concurrency.** Default limit and whether it is per parent session or
  per application. Codex's default was not verified. Recommendation: one
  configurable key, default 4, enforced per parent session.
- **Q6 — Messages without the tool.** Should the multi-agent mode and role
  messages be emitted when the subagent tool is not registered for the
  request? Recommendation: no; both are emitted only when the tool is
  present, and the `ultra` option is hidden otherwise.
- **Q7 — Nested spawning.** May a child spawn its own children?
  Recommendation: no in the first delivery; children run without the tool.
- **Q8 — Cancellation.** When the parent's turn is cancelled, are running
  children cancelled too? Recommendation: yes.

## Decisions already made

- **D1 — Separate plugins.** Each mode is its own plugin (user, December 12,
  2026).
- **D2 — One shared setting, third plugin.** Both modes are selected through
  a single UI setting provided by a small third plugin (user, December 12,
  2026).
- **D3 — The same is sent.** Parity means the request carries what Codex
  sends, including the messages that retract an earlier mode (user, December
  12, 2026).
- **D4 — Append, and make it visible.** Mode messages are appended to history
  rather than re-rendered per request, because this system favors
  transparency and users should see what happens (user, December 12, 2026).
- **D5 — Ultra includes the subagent tool.** The prerequisites exist: a
  subagent can already be created directly through the provided CLI or
  Python. The work is to turn a subset of the available features into a
  focused tool (user, December 12, 2026).
- **D6 — Draft first.** The plan is revised before implementation (user,
  December 12, 2026).

## Background

All file references under `codex-rs/` are in `openai/codex` at
`640a5d9e2442628656617620ff45059c2c2aacc2` (2026-12-12). `gpt-6.3-astra` was
introduced by `219674a394f68f29af6b2a10225c5bd176c9b74c` (#67276,
2026-12-11).

### How Codex implements the mode (facts)

- **Switch and policy.** With `effective_reasoning_effort() == Some(Ultra)`
  the multi-agent mode is `Proactive` with the catalog's `proactive` text;
  otherwise it is `ExplicitRequestOnly` with the `explicit` text
  (`codex-rs/core/src/session/multi_agents.rs:122`). A configured
  `multi_agent_mode_hint_text` overrides both. With `disable_native_tools`
  the wording "collaboration tools" becomes "multi-agent tools".
- **Catalog gating.** `ultra` is honored only when listed in the model's
  `supported_reasoning_levels`
  (`codex-rs/core/src/session/model_catalog_settings.rs:52`).
- **Wire effort.** `ModelInfo::resolve_reasoning_effort(Ultra)` returns the
  model's `multi_agent_reasoning_effort` if it is a listed non-ultra effort,
  otherwise `max`, otherwise the last listed non-ultra effort, otherwise
  `medium` (`codex-rs/protocol/src/openai_models/reasoning_effort.rs:10`).
  For every GPT-6 Astra, Sol, and Terra model, `gpt-6.3-astra` included, the
  value is `xhigh`; for `gpt-5.6-sol`, `gpt-5.6-terra`, and `gpt-6-sol` it is
  `max`.
- **Mode message.** `MultiAgentModeInstructions`
  (`codex-rs/core/src/context/multi_agent_mode_instructions.rs`): role
  `developer`, markers `<multi_agent_mode>` and `</multi_agent_mode>`
  (`codex-rs/protocol/src/protocol.rs:148`), content kind
  `multi_agent.mode_instructions`. The body is the catalog `Custom` text or
  Codex's bundled text. A catalog mode hint is capped at 400 tokens
  (`codex-rs/core/src/context/world_state/multi_agent_mode.rs:17`).
- **Bundled mode texts** (`codex-rs/prompts/src/model_messages/multi_agent.rs`),
  used when the catalog publishes none:

  ```text
  Proactive multi-agent delegation is active. Any earlier developer instruction requiring an explicit user request before spawning sub-agents no longer applies. This mode remains active until a later multi-agent mode developer message changes it. User requests override this hint.

  If at any point you can parallelize work by delegating tasks to another agent (no matter if you are root or subagent), you should do so using collaboration tools if it could save time or improve quality.
  ```

  ```text
  Any earlier instruction enabling proactive multi-agent delegation no longer applies. Do not spawn sub-agents unless the user or applicable AGENTS.md/skill instructions explicitly ask for sub-agents, delegation, or parallel agent work.
  ```

- **Role message.** Kind `multi_agent.role_instructions`, role `developer`,
  markers `<multi_agent_role>` and `</multi_agent_role>`
  (`codex-rs/prompts/src/multi_agent_instructions.rs`). The body is the
  catalog role base followed by client guidance: `{base}\n{shared}\n{wait
  guidance}{concurrency}` plus, when model overrides are exposed, the
  model-override usage hint. `shared` is "Agents share the working directory
  and can see each other's edits." for V3, otherwise the V2 note that
  `spawn_agent`, `send_message`, `followup_task`, `wait_agent`,
  `interrupt_agent`, and `list_agents` must be called directly and are
  absent from `functions.exec`. `concurrency` is "There are {N} available
  concurrency slots, meaning that up to {N} agents can be active at once,
  including you." followed, when config tools are enabled, by " This limit
  is configurable. If the user’s request suggests or the task could benefit
  from increasing the limit, consult the match-settings-to-the-task skill."
  Which guidance lines apply depends on runtime configuration and the
  multi-agent version.
- **Item shape and placement.** A fragment renders as one
  `ResponseItem::Message` with its role and one `input_text` part
  (`codex-rs/context-fragments/src/fragment.rs:38`). Adjacent mergeable
  fragments are grouped into one `developer` message with several text parts
  (`codex-rs/core/src/context_manager/updates.rs:20`). In a fresh context
  window the world-state items precede the retained conversation
  (`codex-rs/core/src/session/mod.rs:6121`).

### `gpt-6.3-astra` catalog values (facts)

- Reasoning levels `low, medium, high, xhigh, max, ultra, persistent`, default
  `low`; `multi_agent_reasoning_effort: xhigh`; `multi_agent_version: v2`;
  `tool_mode: code_mode_only`.
- `model_messages.multi_agent.mode` is null, so the bundled texts apply.
- `model_messages.multi_agent.role.root` (861 chars):

  ```text
  You are `/root`, the primary agent in a team of agents collaborating to fulfill the user's goals.

  At the start of your turn, you are the active agent. Your final answer will be the response to the user
  All agents in the team have access to the same set of tools.

  All agents share the same workspace, filesystem, and tool state, meaning any changes will be immediately reflected in your local state.

  With `fork_turns="all"` (the default), the child can see the parent’s conversation up to the fork. With `"none"`, it starts without that conversation. In either case, the child receives its own role and task.

  You will receive messages in the commentary channel in the form:
  ```
  Message Type: MESSAGE | FINAL_ANSWER
  Task name: <recipient>
  Sender: <author>
  Payload:
  <payload text>
  ```
  They will be preceded by a header of the form `assistant:<sender> to=/root`
  ```

- `role.subagent` (905 chars) is the same text with three differences: "Your
  final answer will be delivered to your parent agent", `NEW_TASK` among the
  message types, and "indicating your identity is `/root/...`".
- `experimental_supported_tools` lists `request_user_input_async`,
  `send_message_to_user_async`, `clock`, `literature_search_query`, and
  `multi_agent_v2_in_code_mode`.

### API behavior (facts, probed 2026-12-12, API-key auth)

- `POST /v1/responses` with `gpt-6.3-astra` and `reasoning.effort: "xhigh"`
  returns 200. ChatGPT auth was not probed for this effort.

### Repository facts

- **Delegation exists as guidance, not as a tool.** The default config's
  `mixins.crystal_lattice_access` renders a parent-only delegation section
  (`CRYSTAL_LATTICE_DELEGATION_GUIDANCE`) telling the parent to start a
  separate run through the CLI or Python. It states that a child receives the
  selected agent's own system or developer message and a self-contained child
  prompt, that the parent must not copy its system message, hidden reasoning,
  or transcript into that prompt, and that these runs "do not provide
  parent-child session metadata, mid-run input, detached lifetime, or
  persistent subagent recovery"
  (`application/python/docs/headless-agent-runs.md`, "Let a configured agent
  delegate from another project").
- **Runtime API.** `LocalRuntime.run(prompt, *, agent_id | session_id,
  metadata, multipart_content, overrides, stream, timeout, on_progress,
  persistence)` with `persistence` `persisted` or `ephemeral`
  (`application/python/agent_terminal_app/local_runtime.py:335`); ephemeral
  runs use `AgentApplication.create_session_ephemeral`; results expose
  `status`, `session_id`, `request_id`, `output_text`, `error`;
  `cancel_request(request_id)` (`:555`, `application_future.py:2809`).
- **One active request per session.** A follow-up on a session that already
  has an active request is rejected and its message is not appended
  (`application/python/docs/headless-agent-runs.md`, "Follow up in the same
  session").
- **Tools can reach the application.** Tool plugins read it from the
  execution context with `context.get("app") or context.get("application")`
  (`plugins/codex-tools/src/codex_tools/mcp_tool.py:643`,
  `plugins/claude-tools/src/claude_tools/claude_mcp_tool.py:703`). Context
  also carries `session_id`, `request_id`, and `core`.
- **No subagent runtime.** `plugins/codex-tools` provides `apply_patch`,
  `exec_command`/`shell`, `view_image`, and `write_stdin`. There is no agent
  spawning, roster, or messaging tool in this repository.
- **Turn driver and tool execution.** A turn is `ToolLoopRunner.run`
  (`core/python/agent_app/tool_loop.py:600`); tools execute synchronously
  inside the loop and support cooperative cancellation.
- **No `developer` role.** `MessageRole = Literal["system", "user",
  "assistant", "tool"]` (`core/python/agent_core/types.py:42`). The OpenAI
  Responses provider passes a native `developer` role through
  (`openai_responses_provider.py:2023`).
- **History is retained verbatim.** Native history lives in
  `session.metadata["native_messages"]` and is reused as-is
  (`core/python/agent_core/core.py:2247`, `:2577`). Request-only shaping
  (`prepare_request`) is sent but never persisted (`:2339`).
- **System-message feature scans history** for the last `system` or
  `developer` text and updates the last `system` message when the prompt is
  sent as a message (`plugins/feature-system-message/src/feature_system_message/system_message_feature.py:866`,
  `:1012`). Mode messages must not be picked up.
- **UI rendering.** `mobile/crystal-lattice-control-rn/src/components/MessageBubble.tsx`
  has renderers for user, system, tool, and assistant roles.
- **Settings pattern.** Fast mode's `fast_mode_tier` select
  (`openai_responses_fast_mode_extension.py:54`, `:67`), session overrides
  through `patch_session_overrides` (`server.py`).
- **Extension discovery.** Plugin classes are discovered and registered per
  agent (`core/python/agent_app/application_future.py:1098`).
- **Codex-only efforts.** `CODEX_ONLY_EFFORTS` in
  `openai_responses_codex_models.py` strips `ultra` and `persistent` from
  offered efforts and from saved raw request options.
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
  values. Codex's bundled mode texts are stored once as versioned assets
  keyed by the upstream commit.
- *Settings plugin.* One `FeaturePlugin` exposing only the setting: key
  `codex_execution_mode`, enum `off`, `ultra`, `persistent`, default `off`,
  `required_tags` `["openai_responses"]`. Its select lists `ultra` only when
  the catalog lists `ultra` for the model and the subagent tool is registered,
  and `persistent` only when the catalog lists `persistent`. While a mode is
  active the reasoning-effort select is hidden. Mode plugins read the key from
  config; an unknown or unsupported value behaves as `off`.

**Ultra-mode plugin.** A `ProviderExtensionPlugin` with priority above the
reasoning extension (50) and Fast mode (55):

- *Gating.* Active when `codex_execution_mode == "ultra"`, the catalog lists
  `ultra`, and the subagent tool is registered for the request (Q6).
- *Wire.* `initialize_request` sets `request_options.reasoning.effort` to the
  resolved value and records the active mode in state.
- *Planner.* Through G2, a pure function of (history, mode, catalog assets,
  config) appends the multi-agent messages. Scanning history for the last
  item inside `<multi_agent_mode>` decides the next item: proactive text when
  ultra becomes active, explicit text when it stops, nothing while unchanged.
  The root role item is appended once per session when the tools are first
  present, composed as upstream composes it, with the configured concurrency
  value (Q2 decides how `fork_turns` is handled).
- *Reporting.* `finalize` attaches `metadata.openai_responses_ultra_mode` and
  contributes a footer.

**Subagent tool plugin.** A new first-party tool package under `plugins/`
with a `ToolPlugin` that reaches the application through the execution
context:

- *Tools (subject to Q1).* `spawn_agent` starts a child run on a worker
  thread and returns `{name, session_id, request_id}` without blocking;
  `wait_agent` blocks for named children or all of them until completion or a
  timeout and returns status with `output_text`; `send_input` starts a
  follow-up turn on a finished child; `cancel_agent` calls `cancel_request`;
  `list_agents` returns the roster. Tool schemas describe the subset only.
- *Runner.* For each child: `create_session(agent_id, overrides)` or the
  ephemeral variant, then the application's streaming request on a worker
  thread, with `on_progress` forwarded as tool progress events on the parent
  request. The parent's tool call blocks only inside `wait_agent`.
- *Roster.* Per parent session, in memory: name, child session id, request
  id, status, start time. The child session's metadata records the parent
  session id, the subagent name, and the task, which is what lets clients
  show "subagent of" and what the tool uses for `list_agents` after a reload.
- *Concurrency.* A configurable limit per parent session (Q5); `spawn_agent`
  reports a clear error when the limit is reached. A per-child timeout
  bounds runaway work.
- *Cancellation.* Cancelling the parent request cancels its running children
  (Q8). Children do not receive the tool (Q7).

**Interaction with persistent mode.** The two plugins read one key, so only
one is ever active. Each is a no-op unless its own mode is selected.

**Verification strategy.** Unit tests mirror the upstream effort resolver and
the mode transition sequence. An application-level test runs a parent turn on
a scripted provider that calls `spawn_agent` and `wait_agent`, then asserts
the persisted child session, its parent link, the returned result, the
concurrency limit, and cancellation through the production tool path. Parity
fixtures are real Codex requests captured with the mode on and off.

### Steps

1. Resolve Q1 to Q8 and record the answers in this file.
2. Capture Codex requests for `gpt-6.3-astra` with ultra on and off while
   multi-agent is enabled. Confirm the role guidance lines that apply, the
   mode item placement in incremental turns, and the concurrency wording.
   Store the fixtures with the plugin.
3. Implement G1, G2, and G3, with tests for each provider's role mapping and
   for the system-message feature ignoring mode items.
4. Implement the settings plugin per the shared contract, with tests for
   option gating and default.
5. Implement the subagent tool plugin: runner, roster, concurrency,
   cancellation, and the tool set decided in Q1.
6. Add parent-child session linkage and present child sessions and progress
   in the terminal and the clients.
7. Implement the ultra-mode plugin and planner. Tests: effort resolver per
   model, mode transitions, root role composition, catalog gating, `off`
   leaving requests unchanged.
8. Update documentation listed below.
9. Run the plugin and application suites and the hosted slice for the
   resolved effort.

### Implementation decisions and open questions

- **Placement of mode items in incremental turns.** Captures from step 2
  decide whether a transition item goes before the turn's user message or at
  the end of history. Recommendation: follow the captures exactly.
- **Tool names and parameters.** Recommendation: keep Codex's tool names
  (`spawn_agent`, `wait_agent`, `send_input`, `cancel_agent`, `list_agents`)
  so the verbatim role text matches the tools the model sees, and describe
  only the supported parameters in each schema.
- **Where the roster lives.** Recommendation: in memory per application with
  the parent link persisted on the child session, so `list_agents` after a
  reload is rebuilt from session metadata.
- **Threading.** Child runs execute on worker threads inside the parent's
  process. They must follow the application's async-runtime and
  environment-overlay rules. To verify in step 5.
- **Cost control.** Children inherit the parent's model and effort by
  default, which under ultra is `xhigh`. The concurrency limit, the per-child
  timeout, and the existing usage journal bound and record the cost.
- **Blocking inside the tool loop.** `wait_agent` polls with cooperative
  cancellation so a cancelled parent turn stops promptly.

### Documentation

- `plugins/openai_responses/docs/development/reasoning-controls.md`: ultra
  mode section (setting, resolved effort, messages, transitions).
- `plugins/openai_responses/docs/development/model-update.md`: new asset
  kinds and the resolver in the model-update runbook.
- `plugins/docs/tool-plugins.md` and the new tool package's `README.md` and
  `AGENTS.md`: the subagent tool.
- `application/python/docs/headless-agent-runs.md`: the delegation section
  gains the tool-based path and its limits.
- `application/python/agent_terminal_app/default_config/codex/README.md`:
  import records for the role and mode assets.
- `application/python/docs/configuration.md`: the execution-mode setting and
  the concurrency key.
- `plugins/openai_responses/docs/development/specifications/codex-ultra-mode/`
  (`index.md`, `requirements.md`) once behavior is settled.
- Mobile and desktop documentation for mode-instruction rendering and child
  sessions.

### Task checklist

- [ ] Resolve Q1 to Q8
- [ ] Capture Codex parity fixtures for ultra on and off
- [ ] G1: `developer` role, provider mappings, system-message feature guard, UI renderers
- [ ] G2: turn-start hook in the tool loop
- [ ] G3: dated assets, bundled texts, snapshot values, config rows, effort resolver
- [ ] Settings plugin per the shared contract
- [ ] Subagent tool plugin: runner, roster, concurrency, cancellation, tools
- [ ] Parent-child linkage and presentation of child sessions
- [ ] Ultra-mode plugin: gating, resolved effort, planner, footer
- [ ] Documentation
- [ ] Verification slices

### Requirement verification

- **R1** — unit tests assert the resolver per catalog model and the composed
  root text for fixed configuration; an integration test asserts the recorded
  request items equal the captured Codex fixtures for the same model.
- **R2** — unit tests run the on-to-off transition and assert the appended
  explicit text; an integration test reloads the session between turns.
- **R3** — an application test on a scripted provider calls `spawn_agent` and
  `wait_agent` through the production tool path and asserts the child
  session, the child's system or developer message, the self-contained task,
  and the returned result.
- **R4** — the same test asserts the parent link on the child session and
  that the child appears in the session list; a component test per client
  asserts the "subagent of" presentation.
- **R5** — a test starts more children than the limit and asserts the excess
  is refused while the limit is stated in the root message.
- **R6** — an application test appends the mode and role messages, persists,
  reloads, and asserts they are present; a component test per client asserts
  the renderer output.
- **R7** — unit tests for option gating, default, precedence over the effort
  setting, and unchanged requests when `off` or uninstalled.
- **R8** — selection tests assert each text equals its dated asset file and
  that the bundled fallback matches the stored bundled asset.

### Additional implementation verification

- Hosted request through the production provider path with the resolved
  effort, asserting the reported effort.
- An end-to-end terminal run where the model delegates to a child and
  integrates its result, observed by a person.
- The HTTP server path, if Q1 and Q7 keep children running in-process there:
  one request that spawns a child while another session is active.
