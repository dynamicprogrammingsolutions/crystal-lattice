# Effective Agent Context and Delegation Guidance

Give agents concise, relevant Crystal Lattice access guidance backed by
effective request context, natural instruction inspection and child-only
customization, and discoverable documentation and source.

## Requirements checklist

- [ ] **R1 — Applicability and positive wording:** Config-owned access guidance
      directly addresses the acting agent and identifies when it applies:
      agent/model/capability discovery, delegated runs, progress/results,
      cancellation, follow-ups, session/message investigation, snapshot
      inspection, and Crystal Lattice configuration/instruction inspection or
      customization. Receiving the guidance must not imply a request to
      perform an operation. Remove the prohibition about copying the parent's
      system message, hidden reasoning, or transcript and configuration-facing
      wording such as "Enabling this guidance."
- [ ] **R2 — Effective context and delegation defaults:** Guidance dynamically
      identifies the current configured agent ID, effective model, and
      available reasoning settings after request/session overrides and
      applicable configuration/model variants. It directs agents to use these
      values for delegation by default and honor explicit user choices.
      Concurrent requests must not share or overwrite this context.
- [ ] **R3 — Child instructions and assignments:** Guidance explicitly states
      that a new child does not receive the parent's conversation, explains
      how to compose a self-contained user assignment, and distinguishes
      concrete assignment content from deliberate child system/developer
      customization. Follow-ups retain the child's own history. Keep the
      configured base instructions for ordinary assignments. Do not teach the
      parent how to structure its own instructions or introduce task-file or
      audit-specific prompting policy.
- [ ] **R4 — Instruction inspection and composition:** Natural Python and CLI
      operations inspect effective compiled system/developer instructions for
      proposed agent/settings without an inference request and support
      child-only instruction append while preserving the configured base.
      Inspection agrees with actual execution. These operations do not mutate
      the parent, source configuration, or unrelated sessions.
- [ ] **R5 — Required documentation lookup and resource discovery:** Guidance
      mandates locating and reading the relevant documentation when an
      operation or option is insufficiently explained in the snippet. Expose
      the active config, application documentation, plugin locations, and
      available application/core source locations with explicit lookup
      directions and accurate availability across supported runtime layouts.
      Custom plugins are located through their active config references.
- [ ] **R6 — Accurate access variants:** Full CLI+SDK and CLI-only guidance
      remain inspectable in configuration, use their existing mutually
      exclusive availability checks, and accurately advertise only operations
      and resources supported by the selected runtime.

Parent Task:
`tasks/20260825-crystal-lattice-product-positioning-and-website/000-main.md`

Depends On:
`tasks/20260825-crystal-lattice-product-positioning-and-website/023-bounded-headless-activity-and-session-read-views.md`

## Scope and approval

The user approved recording this delivery and the prompting direction below.
This task file does not authorize implementation. The execution plan remains
Draft until the public-interface and instruction-lifetime decisions are
reviewed.

There are no unresolved requirement questions. The remaining material design
decisions are collected under the execution plan. The default-setting
requirement is satisfied by accurate effective context and deliberate use of
the existing agent/setting selectors; it does not require automatic copying
of arbitrary parent configuration.

Full instruction replacement, broad config overlays, generic headless action
discovery/execution, telemetry, HTTP/TypeScript/frontend expansion, and
model-facing persistent-subagent tools are outside this delivery. Personal
config migration requires a separate explicit request.

## Supporting details

- **Fact:** The current config-owned guidance lives in
  `application/python/agent_terminal_app/default_config/config.json` under
  `mixins.crystal_lattice_access`. It has full and CLI-only access text plus a
  shared delegation section. Helper code owns availability, gating, and UI
  contribution rather than instruction prose.
- **Fact:** `LocalAgentRuntime.describe_agent()` and `agents --details`
  expose safe configured defaults and schemas, not the running parent's
  complete effective context. Python `overrides` and repeated CLI `--set`
  already apply request-scoped settings through configuration resolution.
- **Fact:** `feature-system-message` has a non-mutating
  `show_compiled_system_message` session action using the ordinary
  initialization/compilation path without an inference request. Natural
  headless preview and append interfaces are missing.
- **Fact:** `feature-system-message` runtime helpers can inspect effective
  `CONFIG`, and earlier features can provide request-scoped
  `state["system_message_variables"]`. Inspect the actual request lifecycle
  before selecting the context injection point; these mechanisms alone do
  not establish that the current agent identity and final effective model are
  available at the correct time.
- **Fact:** The runtime already provides the exact CLI invocation, active
  config/session root, applicable interpreter/API module, application docs,
  public docs URL, and `BUILTIN_PLUGINS`. It does not expose an explicit
  application/core source-location mapping.
- **Fact:** Task 023 supplies bounded progress/results, exact session lookup,
  snapshot inventory, and explicit read views. Preserve those contracts.
- **Fact:** The relevant broader gaps are recorded in
  `tasks/20260825-crystal-lattice-product-positioning-and-website/021-headless-agent-runs-and-optimized-history-api.md`,
  under "Further gaps recorded for separate delegation" and "Priority 1:
  direct delegation ergonomics." That task's completed outcomes remain
  complete.
- **Scope ownership:** Generic headless actions remain a separate follow-up
  in
  `tasks/20261016-provider-login-experience/010-codex-browser-login-and-method-selection.md`,
  under "Separate generic follow-up: headless action discovery and
  execution." That record is present on newer `develop`; this worktree
  predates the provider-login changes. Reassess the target branch before
  implementation. Instruction inspection can reuse the existing application
  and compilation boundaries without requiring the complete generic action
  API.

## Agreed prompting direction

The following is target wording, not a claim that the missing interfaces
already exist. Keep the final prompt concise and write from the acting
agent's perspective:

> Use Crystal Lattice when the user requests agent or model discovery,
> delegated work, run progress or results, follow-ups, cancellation, session
> or message investigation, snapshot inspection, or Crystal Lattice
> configuration and capability inspection.
>
> For delegation, use the current agent, model, and reasoning settings shown
> below unless the user requests different settings.
>
> A new child session receives its selected agent's configured instructions
> and the user message you supply. It does not receive this conversation.
> Write a self-contained user message containing the objective, relevant
> facts and decisions, input locations, scope, constraints, and expected
> result.
>
> Keep the child's configured instructions for ordinary assignments.
> Customize them when the child needs a particular role or working method.
> Put the concrete assignment and its supporting context in the user
> message. Inspect the effective compiled instructions when evaluating an
> unfamiliar agent or changing its instructions.
>
> Before using an unfamiliar operation or an option whose behavior is not
> explained here, locate and read the relevant section in the application
> documentation at `<runtime-provided docs path>`. Use the index and section
> headings to find the CLI/SDK, session-query, snapshot, or
> instruction-configuration guidance you need.
>
> For plugin capabilities, inspect the active configuration and runtime
> descriptors first. When their meaning or usage remains unclear, read the
> owning plugin's README and relevant documentation. Inspect source when the
> documentation leaves an implementation question unresolved.

Integrate this direction with existing concise progress/result and
persistence guidance. Include capability discovery and instruction
customization in the applicability text when the corresponding surface is
available. Use positive instructions about the child's input rather than a
blanket prohibition on inspecting system messages. No explanation of what
belongs in the parent's own system message is needed.

## Execution plan

Status: Draft

Keep the application package as owner of the public local Python/CLI
interfaces and runtime resource discovery. Reuse `agent_app` effective
configuration resolution and the feature/provider instruction compilation
path. Preview and execution must share their effective settings and
composition rules; do not reconstruct a second template renderer from raw
config or an old stored compiled-message snapshot.

Supply current agent/model/reasoning context through a request-scoped
application/feature context into the config-owned template. Process-wide
environment variables are unsuitable for request identity because several
sessions can run concurrently. Runtime-owned location values can retain
their established role. Preserve provider/plugin ownership of setting names
and model-dependent configuration variants.

Expose a natural preview operation through both the SDK and CLI, with small
effective-context output and explicit access to the full compiled
instructions. Reuse the existing non-mutating initialization/inspection
boundary. Provide child-only append through the same shared composition path
for preview and execution. Exact function names, flags, full-text rendering,
and append lifetime remain decisions below.

Extend runtime-layout resource discovery for available application/core
source. Preserve honest source, bundled-Python, and frozen CLI-only
capabilities. Direct agents to the active config and descriptors, the
relevant application documentation, the owning plugin's README/docs, and
then implementation source as needed. Do not assume a repository checkout or
that a custom plugin lives under `BUILTIN_PLUGINS`.

Implement the runtime surfaces before advertising them in either access
variant. Keep static prose and dynamic placeholders inspectable in
configuration; helpers supply context values and capability/gating logic.
Update maintained documentation and generated references through their
sources once public behavior is verified.

### Implementation decisions and open questions

- **Open decision — Public inspection surface:** Select the CLI command,
  Python method, agent/session selectors, and proposed-setting inputs.
  Recommendation: one shared inspection operation that can expose effective
  context and optionally compiled instructions, reusing existing setting
  resolution rather than adding provider-specific commands.
- **Open decision — Append inputs and lifetime:** Select the Python argument
  and CLI text/file input forms, and decide whether appended instructions are
  request-only or retained for later turns of that child. This affects
  follow-up behavior and potentially persisted data; obtain approval before
  implementing either contract.
- **Open decision — Preview result and full-text access:** Decide the small
  structured result and how a CLI caller explicitly retrieves long
  instructions without recreating oversized ordinary command responses.
  Preview/execution agreement must be assessed at the actual provider input.
- **Open decision — Context availability:** Establish the injection point
  after applicable configuration resolution and how available reasoning
  settings are represented through generic plugin contracts. Do not label
  configured defaults as effective request values.
- **Open decision — Source resource representation:** Decide how separate
  application/core locations and unavailable local source are represented
  across layouts, and which maintained public source reference is provided
  when applicable.
- **Approved boundary:** Default selection means using the rendered current
  agent/model/available reasoning settings through supported selectors.
  Automatic inheritance of arbitrary settings, full instruction replacement,
  and broader config overlays are not part of this plan.

### Documentation

- Extend
  `application/python/docs/development/specifications/headless-agent-runs/`
  with planned effective-context, instruction-inspection/composition, and
  resource-discovery contracts and requirement evidence. Use the existing
  specification rather than creating another specification directory.
- Clarify `HLR-062` for positive self-contained assignments and the
  child-instructions/user-message distinction. Add requirements for the new
  outcomes without rewriting historical completion evidence.
- Update `application/python/docs/headless-agent-runs.md` with the supported
  inspection/append operations, default-setting examples, required
  documentation lookup, discovery order, and resource availability.
- Update
  `application/python/docs/configuration-system-messages.md` and the owning
  plugin README where their supported composition or inspection behavior
  changes. Keep general prompting prose concise in the system snippet and
  operational detail in the relevant documentation sections.
- Update runtime/distribution documentation where source-resource discovery
  changes, and refresh generated default-config documentation through its
  maintained generator.
- Document existing-config adoption. Do not migrate personal config as part
  of this task.

### Task checklist

- [ ] Reassess current branch, relevant completed work, and compilation/action
      boundaries; resolve material decisions and present a complete plan.
- [ ] Obtain execution approval and mark the plan Approved.
- [ ] Record the agreed public contracts and planned requirement state in the
      existing headless specification.
- [ ] Implement effective request context and its config-owned rendering.
- [ ] Implement shared instruction preview and child-only append through
      natural Python and CLI surfaces.
- [ ] Implement source-resource discovery and verify layout availability.
- [ ] Revise both config-owned guidance variants and affected documentation.
- [ ] Add focused SDK, real CLI subprocess, concurrency, composition, and
      distribution coverage through production paths.
- [ ] Run sparse real-model behavior scenarios using the actual compiled
      guidance and production tools.
- [ ] Run applicable package/static/documentation checks and record
      requirement evidence and completion status.

### Requirement verification

- **R1 and R3 — Prompt behavior:** Compile the actual full and CLI-only
  guidance. Use sparse model-driven scenarios for an ordinary task and
  explicitly requested Crystal Lattice operations. Check tool traces for no
  unsolicited invocation in the ordinary task; check successful relevant
  operations and a self-contained child assignment in the requested cases.
  Inspect the child's actual provider input to establish that its instructions
  and assignment have the intended roles and that parent conversation is not
  automatically injected.
- **R2 — Effective defaults:** Exercise public SDK and real CLI calls with
  session/request overrides and model-selected variants. Verify rendered
  current values and the actual delegated provider settings, including an
  explicit user-selected alternative. Run concurrent requests with distinct
  contexts and assert isolation. Configured-default descriptor tests alone
  are insufficient.
- **R4 — Preview and execution:** Through SDK and real CLI subprocesses,
  preview proposed settings and append content, then execute with the same
  inputs through the production compiler/provider boundary. Assert agreement,
  preserved base instructions, no inference during preview, and unchanged
  parent/config/unrelated-session state. Test follow-up lifetime only after
  that material contract is approved.
- **R5 — Documentation and resources:** Use source and packaged layout probes
  to verify that advertised config/docs/plugin/source resources resolve
  correctly and availability is accurate. Add a sparse model-driven
  documentation-dependent operation whose needed details are in the relevant
  maintained section, not in the snippet; observe the agent locate/read that
  section and use the documented operation successfully. Reuse existing
  real-provider test infrastructure with its gate explicitly enabled.
- **R6 — Variants and portability:** Preserve all-agent compiled-guidance and
  availability tests, including mutually exclusive full/CLI-only sections and
  disabled unavailable controls. Extend existing source/archive/installer
  smoke coverage for new public surfaces and resources on applicable native
  targets, with local macOS acceptance. Do not equate synthetic path fixtures
  with an installed-runtime smoke.

### Additional implementation verification

- Re-run affected Core/application configuration, initialization, local
  runtime, CLI, access-guidance, and distribution suites. Extend existing
  consumers rather than duplicating compilation or runtime logic in tests.
- Use deterministic provider-input capture for exact composition assertions
  and actual model/tool execution for behavioral evidence. Report skipped
  hosted gates as not run.
- Run changed-file lint/type checks, config JSON validation, documentation
  preparation/build, generated-reference checks, and `git diff --check`.
- Confirm that completed task-023 compact-output/read-view behavior remains
  compatible and that the implementation has not expanded into generic
  actions, frontend/HTTP, persistent subagents, or personal-config migration.