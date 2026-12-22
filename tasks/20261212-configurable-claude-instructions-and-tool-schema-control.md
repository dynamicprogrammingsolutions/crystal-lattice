# Configurable Claude instructions and tool schema control

Deliver model-selected tool instructions and system messages in the existing
Claude tools package, then make the working instruction composition reusable
through generic configuration runtime values and a Tool Schema Control feature
plugin. Keep this as one task with two usable delivery stages.

The user approved this task's scope, structure, and staged handoff on December
12, 2026, then approved the execution plan and requested a commit of the session's
work. The plan is Approved. The user authorized implementation on December 12,
2026. Stage 1 is complete. Subsequent design reviews settled the Stage 2
configuration model, evaluation order and trust boundary. The user requested
implementation after the design commit. Both stages are complete. See the
[completion notes](#completion-notes) for evidence and limitations. The
[completed follow-up](#post-completion-follow-up) describes the current
shipped mixins, inspection output and session commands.

## Requirements checklist

- [x] **R1 — Model-selected instructions.** Model-specific tool instructions
  and system-message sections are selected through configuration `$variants`.
  Changing the model updates effective instructions using the existing
  system-message feature.
- [x] **R2 — Explicit Sonnet defaults.** Sonnet instructions are the tool
  defaults and are also explicitly configured. Other models using the Claude
  tools receive those defaults unless configuration selects an alternative.
- [x] **R3 — Editable instruction configuration.** Keep ordinary execution
  settings mostly flat. Stage 1 delivers flat tool-owned customization keys.
  Stage 2 selects complete model-specific instructions in generic schema
  settings. Independent options select small inline fragments without
  multiplying template files; genuine computed values use shared pure
  helpers. Each tool need not define duplicate text-customization keys.
- [x] **R4 — Working updated tools and schemas.** The existing Claude tools
  provide the updated schemas and corresponding execution behavior, including
  `Read.allow_large`, `WebFetch.offset`, and `Grep.-o`; Bash honors its configured
  model-visible output limit.
- [x] **R5 — Generic runtime configuration.** Generic runtime configuration
  supports typed computed values and explicit template rendering, sharing
  helpers with tool-owned compilation and system-message composition.
- [x] **R6 — Tool Schema Control.** A generic feature plugin provides
  configuration-driven tool availability, tool-description overrides,
  input-description overrides, and inspection of effective schemas across
  supported schema representations.
- [x] **R7 — Composition and placeholder boundaries.** Tool-owned compilation
  and generic overrides coexist with explicit precedence and placeholder
  handling. Literal text remains literal unless rendering or evaluation is
  explicitly requested.
- [x] **R8 — Existing package and data boundaries.** Use the existing Claude
  tools package and shared pure helpers, preserve state/context boundaries,
  and introduce no new tool-value publication mechanism.
- [x] **R9 — Usable staged delivery.** Stage 1 is a working Claude tool,
  schema, instruction, and configuration update usable without Stage 2. Each
  stage ends in a documented, verified deliverable state.

## Scope and open questions

Included:

- The existing `plugins/claude-tools` package, its instruction assets and
  behavior fixtures, shared execution engines where needed, and shipped
  application configuration.
- Generic runtime-value evaluation owned by the configuration subsystem,
  consumed by system-message composition and Tool Schema Control.
- One effective resolver for requests, settings, inspection and other
  consumers. The [integration work](#existing-mechanisms-to-correct-in-stage-2)
  covers the existing loader, merge, override and prompt behavior it relies on.
- A new generic first-party plugin named **Tool Schema Control**, package
  `tool-schema-control`, plugin ID `tool_schema_control`.
- Headless configuration and inspection, with a read-only action using existing
  action/display facilities. Session overrides use the application's existing
  persistence mechanism.
- Shipped instruction composition through directly editable generic schema
  settings. Model-specific static text lives in complete instruction files;
  independent options select inline fragments. Code calculates effective
  values through shared pure helpers named for the values they return.
- Focused specifications, consumer documentation, and verification within the
  stage owning each behavior.

Outside this task:

- A new Claude tools package, a request-values registry, a producer publication
  hook, or a tool-metadata bridge.
- Arbitrary dependencies between computed settings, a generic `CONTEXT`
  namespace and durable storage for generic memoization.
- Generic frontend grouping controls and the grouped rich editor. The backend
  must have usable identities and editable-field information for that later
  work, but this task does not deliver its frontend contract or renderers.
- New Agent, Monitor, ToolSearch, scheduling, or automatic-resumption runtimes.
  A captured schema is not an implementation of those capabilities.
- Native background-execution parity beyond truthful descriptions and applying
  the output policy to completed results.
- Production deployment, live personal-config rollout, or new software updates.
  Preserve unrelated in-progress changes and existing authentication settings.

The implementation decisions below record the selected behavior. The ground
facts and earlier implementation notes describe the state when each review
was performed.

## Ground facts and references

### Observed Claude Code behavior

The December 11, 2026 investigation compared installed Claude Code 2.1.154 and
2.1.346 using the documented proxy/Ollama method and a local fake Anthropic
Messages endpoint. It retained 19 matching cases per version, 38 in total.
This is the pinned investigation baseline, not a claim about the latest
release when execution begins.

The fake endpoint records requests assembled by the real CLI and returns a
fixed response. Those runs prove request construction, not tool execution
semantics or server acceptance of every requested model ID.

Observed differences relevant to this task:

- In 2.1.346, the selected Sonnet 5.5 and Haiku 5.5 standard-tool definitions
  match. Opus 5.5 differs in Bash's dedicated-tool/command guidance.
- System-message variants differ. Sonnet 5.5 uses compact common sections;
  Opus 5.5 and Haiku 5.5 have additional model-specific text. Older captured
  models have other variants.
- `Read` advertises `allow_large`; `WebFetch` advertises `offset`; `Grep`
  advertises `-o`, which the local implementation lacks.
- Some new default tools are deferred behind ToolSearch. Their absence from
  the initial request does not establish removal. Explicitly selecting Glob
  and Grep still exposes them.
- Some CLI environment/model instructions occur in a system-role message
  inside `messages`, in addition to the top-level `system` blocks. Both must
  be considered when extracting relevant instructions.
- Captured text includes assumptions about Claude Code memory, background
  execution, and other facilities. Crystal Lattice instructions must describe
  the facilities actually available here.

Sources:

- [Investigation report](../plugins/claude-tools/investigation/notes/cli-refresh-2026-12-11.md).
- [Comparison summary](../plugins/claude-tools/investigation/fixtures/cli-requests/comparison-2.1.154-to-2.1.346/summary.json).
- [Pinned 2.1.346 captures](../plugins/claude-tools/investigation/fixtures/cli-requests/2.1.346/).
- [Investigation workflow](../plugins/claude-tools/investigation/README.md).
- [Fake-endpoint capture script](../plugins/claude-tools/investigation/scripts/capture_claude_requests.py).
- [Original system-message investigation](../plugins/claude-tools/investigation/scripts/investigate_system_message.py).

Some investigation files were untracked in the shared workspace when this
handoff was authored. Verify that required inputs are available before use;
preserve the maintained capture scripts and normalized evidence needed for the
change without staging unrelated work. Raw logs remain ignored and are not
specification or fixture sources to commit.

### Implementation baseline (before execution)

- Bash reads timeouts and cwd settings but does not honor `max_output_chars`.
  A probe configured `max_output_chars: 100` and received 12,000 characters in
  both ordinary text and Anthropic-native tool-result content.
- The shared foreground shell runner accumulates complete output. Terminal
  `tool_output_char_limit` and `tool_output_line_limit` settings affect display,
  not the model's tool result.
- Read rejects unrestricted full text reads above 256 KiB; ranged reads follow
  another path. The semantics of `allow_large` must cover both.
- WebFetch truncates extracted page content before summarization and caches
  results by URL and prompt. Offset-aware behavior needs an appropriate page
  selection point and cache identity.
- The shared search engine has no `only_matching` option. Adding `-o` to a
  schema alone would not implement it.
- The current system-message feature renders per request and provides compiled
  message inspection. Its model-change/stability responsibility remains.
- Feature `prepare_tools` can transform tool descriptors before provider and
  feature request initialization. `ToolDescriptor` and the existing catalog
  and effective-schema APIs support the generic policy/inspection work.
- Tool interop has readers for descriptions and parameter schemas, but a
  format-independent editing mechanism needs deliberate implementation.

Entry points:

- [Claude Bash](../plugins/claude-tools/src/claude_tools/claude_bash_tool.py),
  [Read](../plugins/claude-tools/src/claude_tools/claude_read_tool.py),
  [Grep](../plugins/claude-tools/src/claude_tools/claude_grep_tool.py), and
  [WebFetch](../plugins/claude-tools/src/claude_tools/claude_web_fetch_tool.py).
- [Shared shell engine](../plugins/tool-compat-shared/src/tool_compat_shared/shell_engine.py),
  [search engine](../plugins/tool-compat-shared/src/tool_compat_shared/search_engine.py),
  and [background process runtime](../plugins/tool-compat-shared/src/tool_compat_shared/background_processes.py).
- [Tool descriptor/protocol types](../core/python/agent_core/types.py),
  [Core tool-policy pipeline](../core/python/agent_core/core.py),
  [interop](../core/python/agent_core/tool_interop.py), and
  [existing disable-all feature](../core/python/plugins/tool_gating_feature.py).
- [System-message feature](../plugins/feature-system-message/src/feature_system_message/system_message_feature.py)
  and [its public contract](../plugins/feature-system-message/README.md).
- [Application default config](../application/python/agent_terminal_app/default_config/config.json),
  [Claude runtime helper](../application/python/agent_terminal_app/default_config/system_messages/helpers/claude_runtime.py),
  and [environment helper](../application/python/agent_terminal_app/default_config/system_messages/helpers/render_claude_environment_section.py).

### Configuration and lifecycle facts

The actual control is `$variants`, with `$when` and optional `$matches`.
Selection uses an immutable preview of base configuration plus explicit
overrides. Matching overlays apply in order, and explicit overrides apply last.
Model changes recompute from the clean base.

Arrays replace in both shallow and deep merges. Independent root `$variants`
lists in separate mixins can therefore overwrite one another. The existing
Anthropic reasoning variants must survive instruction-profile composition.
Also, selecting a value in one variant cannot make another variant's condition
start matching.

Static loading currently repeats the order of placeholders, includes,
mixins and variant validation in [application startup](../core/python/agent_app/application_future.py)
and [the loader used by packaging](../core/python/agent_app/config.py).
`${file:...}` loads whole strings. In a file-loading probe the root document
expanded `${env:LABEL}` inside expression source and unwrapped `$raw` before
later passes. A JSON include retained its placeholder and `$raw` wrapper.

The existing per-key `$merge` rule replaces a whole child in a direct merge
and on a variant declared at that child's parent. A root variant carrying the
same rule deeper in the overlay lost it during recursive selection. Both
`$template` and `$code` then survived on one description.

The [session settings task](20261207-session-settings-resolved-values-and-defaults.md)
established separate base and effective views. The HTTP probe confirmed that
model and option overrides select rules, `null` masks a value, and deleting
the override restores inheritance. A request-only override supplied to the
application resolver left the session's effective view unchanged.

For the instruction values identified here, effective configuration and
existing inputs are sufficient. Effective timeout/output limits can be
calculated independently. Cwd-persistence wording is an inline choice based
on an execution option, not a live working-directory observation. Git and
model-selected command instructions are static prose. None requires access
to another plugin's private state.

Tool state is separate from shared provider/feature state. Contexts are
constructed at different stages. Tool preparation is cached by effective
configuration. These are reasons to share pure computation for this work,
not reasons to add a mutable cross-plugin store.

References:

- [Configuration variants](../application/python/docs/configuration-variants.md)
  and [mixins](../application/python/docs/configuration-mixins.md).
- [Request configuration resolution](../core/python/agent_app/config.py)
  and [variant resolver](../core/python/agent_app/config_variants.py).
- [Settings endpoints](../application/python/agent_terminal_app/server.py),
  [settings controller](../packages/frontend-sdk/src/sessionSettings/sessionSettingsController.ts)
  and [value attribution](../packages/frontend-sdk-react/src/sessionSettings/logic.ts).
- [Codex outer template](../application/python/agent_terminal_app/default_config/system_messages/codex/template.md)
  and [Kimi timestamp helper](../application/python/agent_terminal_app/default_config/system_messages/helpers/render_kimi_working_environment_section.py).
- [Configuration-composition specification](../core/python/docs/development/specifications/application-configuration-composition/index.md).
- [Tool preparation contract](../plugins/docs/tool-plugins.md).
- Historical UI investigation: `tasks/20260908-bash-cwd-and-tool-schema-transparency/020-tool-schema-transparency.md`.
  This is a background reference; its grouped frontend requirements are not
  delivered or marked complete by this task.
- Design conversation: session `bc10cb21-363a-4d24-ac8f-7a9a11e62c51`;
  messages 132, 160, 161, 182, 185, 190, 191, 196, and 197 contain the
  investigation, corrections, and final convergence. Earlier messages contain
  superseded proposals; the design below is the consolidated direction.
- The automatic snapshots dated December 12, 2026 at 08:31:52 UTC and
  21:59:28 UTC preserve the original discussion. The later review clarified
  that generic configuration contains the editable text directly, code is
  used for dynamic values, and helper files are referenced in the plugin
  directory without a configuration-local forwarding file.

## Proposed design

The design below records both deliveries. Stage 1 describes the original
standalone tool behavior. The [Stage 2 example](#representative-stage-2-default-configuration)
shows how the shipped configuration now composes instructions.

The generic specifications own evaluation and tool-policy semantics:
[runtime values](../core/python/docs/development/specifications/configuration-runtime-values.md)
and [Tool Schema Control](../plugins/tool-schema-control/docs/development/specification.md).
This task owns the concrete Claude use case, assets, shared helpers, migration,
and execution plan. The configuration examples remain here so the design can
be reviewed as a standalone document.

### Ownership and responsibilities

| Component | Responsibility |
|---|---|
| Configuration and `$variants` | Author static text/templates directly, select model-specific content, and configure ordinary execution settings. |
| Existing Claude tool implementations | Own callable schemas, execution semantics, accurate default descriptions, and pure instruction-value helpers. |
| Existing system-message feature | Own system-message compilation, model-change behavior, and inspection. |
| Application configuration resolver | Select trusted definitions, evaluate them against ordinary `CONFIG` inputs and apply explicit override data. |
| Tool Schema Control | Apply generic schema defaults, explicit overrides, availability policy, and effective-schema inspection. |

Model-name routing belongs in configuration. Tools consume the resolved
settings. All Claude-specific work stays in `plugins/claude-tools`; the new
package is a generic feature plugin, not another Claude tools implementation.

### Stage 1 configuration and shared helpers

Stage 1 is implemented. Its initial flat instruction surface is recorded
below as the independently usable first delivery. Stage 2 moves shipped
schema customization into the generic maps; those maps do not refer back to
these tool-specific text settings.

| Key | Purpose |
|---|---|
| `bash_description_template` | Main instruction template. |
| `bash_parameter_descriptions` | Descriptions for supported input fields. |
| `bash_cmd_guidance` | Dedicated-tool versus shell-command guidance. |
| `bash_cwd_guidance` | Overrideable working-directory guidance. |
| `bash_timeout_guidance` | Overrideable timeout guidance. |
| `bash_background_guidance` | Truthful guidance about supported background behavior. |
| `bash_git_guidance` | Independently useful git guidance. |
| `max_output_chars` | Existing setting, newly honored for model-visible Bash results. |

Use the analogous `<tool>_description_template` and
`<tool>_parameter_descriptions` convention for the other existing tools.
Parameter-description maps are justified exceptions to flat keys.

Guidance overrides change explanatory text; execution options continue to
control actual behavior. Shipped defaults must agree with those options.
Keep existing Bash cwd/presentation options coherent with both the tool
description and system-message guidance.

For example:

```json
{
  "bash_description_template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash.md}",
  "bash_cmd_guidance": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash-commands-sonnet.md}",
  "bash_parameter_descriptions": {
    "command": "The command to execute."
  },
  "max_output_chars": 10000,
  "$variants": [
    {
      "$when": {
        "model": "claude-sonnet-5-5"
      },
      "bash_cmd_guidance": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash-commands-sonnet.md}"
    },
    {
      "$when": {
        "model": "claude-opus-5-5"
      },
      "bash_cmd_guidance": ""
    }
  ]
}
```

The base values explicitly select Sonnet for non-Claude consumers as well.
The Sonnet branch is explicit too. An Opus branch can remove the additional
command guidance without duplicating the full description.

Consolidate the relevant root model-profile variants rather than introducing
competing root lists. Retain the Anthropic-specific request/reasoning rules in
that composition with appropriate provider conditions. Test supported direct
and provider-prefixed model IDs; do not infer future profiles from broad
version-number matches or CLI aliases.

Factor description-value computation into pure helpers in the existing
package. The following illustrates the intended interface, not final module
or function names:

```python
def bash_instruction_values(config):
    return {
        "CMD_GUIDANCE": ...,
        "CWD_GUIDANCE": ...,
        "TIMEOUT_GUIDANCE": ...,
        "BACKGROUND_GUIDANCE": ...,
        "OUTPUT_GUIDANCE": ...,
        "GIT_GUIDANCE": ...,
    }


values = bash_instruction_values(effective_config)
description = render_template(
    effective_config["bash_description_template"],
    values,
)
```

This is the Stage 1 composite helper, including both static defaults and
dynamic guidance. Stage 2 extracts pure value calculations from the same
plugin module. Names describe the returned data, for example
`effective_default_timeout_ms`, `effective_max_timeout_ms`, and
`effective_output_limit_chars`; they do not end in `_guidance`. The execution
implementation, fallback compiler, and generic runtime share those
calculations. Helpers return values rather than instruction paragraphs.

Static command/git/background prose belongs inside the complete model-specific
instruction. Independent options such as cwd persistence select small inline
fragments through configuration. No configuration-local forwarding helper,
shared mutation, registry, descriptor metadata bridge, or private-state access
is needed.

Expose the helper through a deliberate importable package surface. Package
instruction resources so tool defaults work in installed distributions as
well as a source checkout.

### Model-selected system messages and assets

Preserve the existing system-message feature and its template/variable
contract. It must compile the selected model's instructions after a model
change. No new stability, template-pinning, or history-ownership mechanism is
needed.

Follow the shipped Codex structure. Keep one stable `system_message.template`
in history. Its `CLAUDE_INSTRUCTIONS` variable supplies the whole selected
model file, including command, workflow and context-management wording and
any Opus or Haiku additions. Use `$variants` for model selection. Keep the
application's other dynamic sections as siblings in the outer template.

```text
{{CLAUDE_INSTRUCTIONS}}

{{ENVIRONMENT_SECTION}}

{{TASKS}}

{{AGENTS_SECTION}}

{{CRYSTAL_LATTICE_ACCESS}}

{{CRYSTAL_LATTICE_CLI_ACCESS}}
```

In the example below, `CLAUDE_INSTRUCTIONS` uses a generic `$template` to
fill `CWD_BEHAVIOR` before the system-message feature sees the resulting
string. The stable outer template then consumes that value alongside the
feature's existing variables. This keeps the cwd substitution independent of
the order of the feature's sibling variables. A complete instruction with
no such bindings can be a plain `${file:...}` value.

In a local echo-provider probe with session export/import between turns,
changing the outer template kept Sonnet's initial text. The stable outer
template with file-backed variable selection followed Sonnet → Opus →
Haiku → Sonnet and preserved an explicit user system message in a separate
session. The subsequent SDK checks exercise the inner template through
the real configuration and request path.

The initial profile map distinguishes Sonnet 5.5, Opus 5.5, and Haiku 5.5
using the recorded differences. Older captured models may select their
recorded profiles explicitly. Other consumers retain the configured Sonnet
baseline. Models with identical complete tool instructions can share one
file. Preserve application-owned TASKS, AGENTS, delegation, and truthful memory
guidance.

Whole model templates and independent option fragments solve different
problems. If three model templates already exist, put their three
model-specific wording variations directly in those files. If cwd persistence
and another independent option each have two values, choose their small
fragments inline; do not create four full templates for each model.
The generic system remains capable of composition, but shipped authoring
should avoid both unnecessary static fragmentation and a cross-product of
template files.

Continue rendering real cwd, shell, platform, and effective model identity.
Move hardcoded model-catalog advice into selected Markdown rather than adding
another Python model-family switch. Do not copy unsupported CLI capabilities
or token-budget hints as facts about Crystal Lattice.

### Updated callable behavior and output policy

Implement each capability before advertising it:

- **Read:** investigate `allow_large` for unrestricted and ranged text reads,
  then implement the observed behavior with a deliberate bounded-output
  policy. Preserve the existing image/PDF enablement behavior.
- **WebFetch:** establish offset and continuation behavior; select the
  appropriate extracted-page range before summarization. Cache identities
  must distinguish effective page/offset settings.
- **Grep:** implement `-o` in the ripgrep and Python fallback paths, including
  the applicable output modes, line numbering, and pagination.
- **Bash:** honor `max_output_chars` for model-visible results. Extract exit
  status and cwd metadata before result truncation. Apply the result policy
  to successful, failed, and already-completed background-command output.

The new callable parameters belong to the implemented tools and can serve
any model using them. Model-specific instruction selection does not require
artificial version gates around implemented capabilities.

Stage 1's approved and implemented policy is a bounded head/tail preview with
an omission marker and no new persistent foreground-output artifacts.
The model-visible result cap does not prove bounded capture memory.

### Stage 2 generic runtime values

Promote reusable evaluation/rendering mechanics into the configuration
subsystem. Providers, tools, and frontends should consume resolved values;
individual plugins should not implement separate parsers for new `$` controls.
Keep `agent_core` independent of the higher application layer when choosing
shared utility locations.

Generic expressions read ordinary configuration values through `CONFIG`.
Consumer-specific inputs such as previous message metadata, tags, models and
UI contributions stay with the feature that supplies them.

The agreed initial structured vocabulary is:

| Construct | Proposed role |
|---|---|
| `${file:...}` | Existing static text loading. |
| `$runtime` | A direct namespace-to-helper-file mapping. |
| `{"$code": "expression"}` | Explicit computation returning a typed value. |
| `memoize_on` beside `$code` | Optional list of ordinary configuration keys used to decide whether to reuse the result. |
| `{"$template": "...", "variables": {...}}` | Explicit rendering with a template input and bindings. |
| `{{NAME}}` | A placeholder inside an explicitly rendered template. |

There is no `modules`/`file` wrapper under `$runtime`, `expression` wrapper
under `$code`, or `text` wrapper under `$template`. No separate `$ref`
operator or embedded `${code:...}` interpolation is required by this use case.
The generic specification defines escaping for declared placeholders.

#### One owner for each evaluation order

Put both orchestration functions in `core/python/agent_app/config.py`.
There are two entry points because loading a document and resolving a
particular request have different inputs and lifetimes. Each order has one
implementation. The generic [evaluation order](../core/python/docs/development/specifications/configuration-runtime-values.md#evaluation-order)
is the contract for effective resolution.

| Entry point | Responsibility | Callers |
|---|---|---|
| Shared static loader behind `load_resolved_config()` | Prepare each trusted document, expand includes, compose mixins and validate variants. `build_agent_config()` composes the provider and agent base. Keep runtime definitions unevaluated. | Application startup and reload, packaging and config-only callers |
| `resolve_request_config()` | Own the sequence from the base and override data to ordinary effective values. Delegate variant matching, merge and expression evaluation to focused functions. | Requests, tool-loop refresh, settings and UI, actions, inspection, CLI and SDK |

`AgentApplication.resolve_effective_config()` supplies the session's stored
overrides and any request overrides. Keep the existing request-over-session
precedence in one shared helper. Callers with no session or no overrides use
the same resolver with fewer inputs. Model variants supply data. A cache hit
can skip a calculation inside the evaluator without changing the order.
The frontend consumes the server's result.

This sketch shows the intended flow with the two override sources already
combined. The internal helper names illustrate responsibilities.

```python
def resolve_request_config(base_agent_config, overrides):
    explicit = overrides or {}
    selector = {**base_agent_config, **explicit}
    selected, errors = resolve_config_variants(base_agent_config, selector=selector)
    raise_if_invalid(errors)
    evaluated = evaluate_runtime_values(selected, explicit)
    return {**evaluated, **explicit}
```

For example, a session can select Opus and a request can set
`max_output_chars` to `25000`. The selector chooses the trusted Opus file,
and the selected output-limit helper reads `25000`. Its Python source and
helper path come only from the trusted configuration. A whole-key override
of `tool_schema_defaults` masks the inherited definitions under that key.
Skip them entirely. Keep `null` masking distinct from deleting an override.
Override values never become executable definitions. Bind helper namespaces
from the trusted declarations, never by looking up `$runtime` in `inputs`.

Verify ownership as well as output. Trace application startup and packaging
to the shared static loader. Trace `resolve_effective_config()`, direct CLI
calls, settings endpoints and tool-loop refresh to `resolve_request_config()`.
Keep phase ordering visible in those two functions. A future change to when
expressions run should require editing only the effective resolver.

Computed values may be strings, objects, arrays, numbers, booleans, or null
where the consuming setting permits them. Preserve `false` and `0` as typed
values. Do not execute unselected branches.

For example, the `variables` operand can be a literal mapping with individual
computed string bindings, or a computation returning the entire mapping.
Code returning a string cannot stand in for that entire mapping. The generic
specification teaches these forms separately. This use case primarily uses
inline option-dependent fragments and computed value bindings. The surrounding
prose stays in complete instruction templates.

Evaluate explicit operands inside their enclosing node. Reading a sibling
setting never triggers its computation. There is no dependency graph or
general cycle resolver. Bootstrap and selector fields must exist before
expression evaluation. Preserve literal protection, one-pass substitution
and configuration-path diagnostics.

System-message compilation remains owned by its existing feature. Extracting
shared evaluation mechanics must preserve its model-change behavior,
inspection semantics, and supported request-time helper inputs.

#### Reuse and prompt stability

Cheap pure helpers can run every time the application needs effective
settings. For a calculation worth caching, an optional declaration can
name its stable inputs. This alternative binding accounts for the fact that
Bash clamps the default timeout to the configured maximum.

```json
{
  "DEFAULT_TIMEOUT_MS": {
    "$code": "str(instructions.effective_default_timeout_ms(CONFIG))",
    "memoize_on": ["shell_timeout_ms", "shell_max_timeout_ms"]
  }
}
```

Omission means normal evaluation. An empty list permits reuse while the
entry survives. Keep storage bounded, in memory and owned by the application.
Isolate agents and sessions. Track the selected expression, location, helper
revision and declared input values. Never expose cached state to plugins or
persist it in settings. Keep the resolver usable without a cache.

Memoization saves repeated computation. A prompt value that must survive a
restart belongs to its consumer. The existing Kimi helper retains a reference
time using `PREVIOUS_METADATA` and `METADATA_UPDATES`. In a local probe the
timestamp survived serialization while the directory listing refreshed.
Keep this behavior. A bare clock read with `memoize_on: []` can change after
eviction. Avoid volatile values in stable prompt prefixes and in the full
configuration used as a model-discovery or tool-preparation cache key.

#### Existing mechanisms to correct in Stage 2

These were the implementation issues identified during review. The fixes and
regression checks stay here. The generic specifications define the resulting
contracts.

1. **Static loading and literals.** Factor the duplicated startup and
   packaging sequence into a shared loader, preserving raw config, diagnostics
   and the resolved environment. Apply static processing once to each trusted
   document, including nested JSON includes. Preserve relative include paths,
   cycle/depth checks and current merge policy. Keep `$raw` opaque until the
   final applicable pass, skip substitution inside `$code` source and preserve
   the standalone `resolve_placeholders()` API. Test each through both loading
   paths, including literal directive-shaped data and unselected branches.
2. **Per-key replacement.** `_resolve_overlay()` retains the outer `$merge`
   while `_resolve_mapping()` strips nested directives before the overlay
   reaches `merge_config()`. Preserve each directive until its owning merge,
   then consume it once. Test a root variant with a nested policy and the
   equivalent variant local to `Bash`. Both must replace the entire description
   while retaining parameter descriptions. A partial `$template` or binding
   edit must still deep-merge. Reject a composed value containing both operators
   before executing it.
3. **Override boundary.** Check all effective-config callers, including
   session reload, ephemeral runs and immediate request overrides. The
   evaluator walks only trusted definitions. Audit existing system-message
   `inline_code`, `code`, `runtime_code`, conditions and helper-provided UI
   paths for later reinterpretation of override data. Preserve trusted file
   scripting. Agree on any change to legacy override handling before changing
   its public behavior. Test with inert sentinels through both session and
   request inputs, including `tool_schema_overrides` and `$runtime` keys.
4. **Settings and execution agreement.** Keep `/config/base` unresolved
   and `/config/effective` aligned with the request resolver for the stored
   session. Preserve the existing override API, deletion and `null` masking.
   Today a `null` cwd override leaves the persistent wording selected while
   `bool(None)` disables persistence in Bash. Reconcile this in the owning
   option and its inline selection, retaining the global settings contract.
   Check missing, true, false, explicit null and reset. Verify effective
   timeouts against execution when the maximum is below the default.
5. **Existing sessions and presets.** Presets that replace the outer
   template must instead select their independent option text. Stage 1
   sessions can retain `{{INTRODUCTION}}` and other old placeholders. Test
   a saved Stage 1 session, a new one and a user-edited system message before
   dropping any legacy variable providers. Preserve explicit user text and
   avoid rewriting history during inspection.

The per-key regression uses this overlay inside a root `$variants` list.
The `description` key belongs to `Bash`, so the policy sits beside it.
The existing contract already allows this placement.

```json
{
  "$when": {"model": "example-model"},
  "tool_schema_defaults": {
    "Bash": {
      "$merge": {"shallow": ["description"]},
      "description": {"$code": "'Replacement text'"}
    }
  }
}
```

The selected definition should contain only `$code` at `description`.
After evaluation the description should be `"Replacement text"`.

### Tool Schema Control and coexistence

Implement `tool_schema_control` as a generic first-party feature using the
existing tool-policy pipeline. Tool execution and callable schema ownership
remain in the tools.

Recommended policy layers:

1. The tool contributes its schema and compiled default descriptions.
2. Configuration/model-selected schema defaults are applied.
3. Explicit user overrides are applied to the affected fields.
4. Availability policy and provider serialization produce the outgoing tools.

Use `tool_schema_defaults` and `tool_schema_overrides` maps for an arbitrary
collection of tools. These maps are justified exceptions to flat keys.
They select complete instructions and author input descriptions directly.
Independent options choose inline fragments; code supplies computed values.
Keep model defaults separate from edited fields so reset reveals the current
model's default.

### Representative Stage 2 default configuration

The following shortened mixin shows model and option selection. Merge it
with the existing providers for environment, TASKS, AGENTS and access
variables. The shipped `claude/template.md` contains the stable outer
template shown [above](#model-selected-system-messages-and-assets).

Bash demonstrates whole-model template selection plus an independent inline
cwd fragment. Glob demonstrates a complete plain description requiring no
runtime rendering. The same generic maps cover the other tools.

The shipped files include `bash-sonnet.md`, `bash-opus.md` and the three
`system-*.md` instruction profiles. Haiku shares the Sonnet Bash file.
The example shows Bash and Glob, using direct model IDs for readability.
The full mixin also supplies the other tools and compatibility variables for
existing sessions. Its model conditions cover provider-prefixed IDs.

```json
{
  "$runtime": {
    "instructions": "${env:BUILTIN_PLUGINS}/claude-tools/src/claude_tools/instructions.py"
  },
  "bash_cwd_persistence": true,
  "shell_timeout_ms": 120000,
  "shell_max_timeout_ms": 600000,
  "max_output_chars": 10000,
  "tool_schema_defaults": {
    "Bash": {
      "description": {
        "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash-sonnet.md}",
        "variables": {
          "CWD_BEHAVIOR": "The working directory persists between foreground commands. Shell environment changes do not.",
          "CD_PREFERENCE": "Prefer absolute paths and avoid unnecessary cd.",
          "DEFAULT_TIMEOUT_MS": {
            "$code": "str(instructions.effective_default_timeout_ms(CONFIG))"
          },
          "MAX_TIMEOUT_MS": {
            "$code": "str(instructions.effective_max_timeout_ms(CONFIG))"
          },
          "MAX_OUTPUT_CHARS": {
            "$code": "str(instructions.effective_output_limit_chars(CONFIG))"
          }
        }
      },
      "parameter_descriptions": {
        "command": "The shell command to execute.",
        "timeout": "Optional foreground timeout in milliseconds.",
        "run_in_background": "Start a managed background command. The foreground timeout does not limit its lifetime."
      }
    },
    "Glob": {
      "description": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/glob.md}"
    }
  },
  "tool_schema_overrides": {},
  "system_message": {
    "template": "${file:${env:CONFIG_DIR}/system_messages/claude/template.md}",
    "variables": {
      "CLAUDE_INSTRUCTIONS": {
        "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/system-sonnet.md}",
        "variables": {
          "CWD_BEHAVIOR": "The working directory persists between foreground commands. Shell environment changes do not.",
          "CD_PREFERENCE": "Prefer absolute paths and avoid unnecessary cd."
        }
      }
    }
  },
  "$variants": [
    {
      "$when": {
        "model": "claude-sonnet-5-5"
      },
      "tool_schema_defaults": {
        "Bash": {
          "description": {
            "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash-sonnet.md}"
          }
        }
      },
      "system_message": {
        "variables": {
          "CLAUDE_INSTRUCTIONS": {
            "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/system-sonnet.md}"
          }
        }
      }
    },
    {
      "$when": {
        "model": "claude-opus-5-5"
      },
      "tool_schema_defaults": {
        "Bash": {
          "description": {
            "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/tool_instructions/bash-opus.md}"
          }
        }
      },
      "system_message": {
        "variables": {
          "CLAUDE_INSTRUCTIONS": {
            "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/system-opus.md}"
          }
        }
      }
    },
    {
      "$when": {
        "model": "claude-haiku-5-5"
      },
      "system_message": {
        "variables": {
          "CLAUDE_INSTRUCTIONS": {
            "$template": "${file:${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/system-haiku.md}"
          }
        }
      }
    },
    {
      "$when": {
        "bash_cwd_persistence": false
      },
      "system_message": {
        "variables": {
          "CLAUDE_INSTRUCTIONS": {
            "variables": {
              "CWD_BEHAVIOR": "The working directory does not persist between commands; chain `cd dir && cmd` in a single Bash call."
            }
          }
        }
      },
      "tool_schema_defaults": {
        "Bash": {
          "description": {
            "variables": {
              "CWD_BEHAVIOR": "The working directory does not persist between commands; chain `cd dir && cmd` in a single Bash call."
            }
          }
        }
      }
    },
    {
      "$when": {
        "bash_permissive_cd_guidance": true
      },
      "system_message": {
        "variables": {
          "CLAUDE_INSTRUCTIONS": {
            "variables": {
              "CD_PREFERENCE": "Prefer absolute paths; use cd when a command needs a particular directory."
            }
          }
        }
      },
      "tool_schema_defaults": {
        "Bash": {
          "description": {
            "variables": {
              "CD_PREFERENCE": "Prefer absolute paths; use cd when a command needs a particular directory."
            }
          }
        }
      }
    }
  ]
}
```

The shipped composition retains the existing provider-conditioned reasoning
rules in the consolidated variant list.

The base explicitly selects Sonnet for non-Claude consumers as well. Each
model's selected files contain its command, Git and context-management prose
in full. The system-message variants change only the inner file selected by
`system_message.variables.CLAUDE_INSTRUCTIONS.$template`. The outer template
stays identical, including after a model switch in a saved conversation.

The independent cwd option selects a small inline `CWD_BEHAVIOR` fragment for
both consumers. Deep merge preserves the model-selected template and numeric
bindings. A second independent option can select its own fragment in another
overlay; neither option requires new whole-template combinations. With two
binary options, test four effective combinations while the number of complete
files remains determined by the actual model profiles.

The only Bash-specific top-level keys here configure execution. There is no
`bash_description_template`, `bash_cmd_guidance`, or
`bash_parameter_descriptions` lookup in generic composition.

The selected Bash file contains the following wording around its variable values.

```text
Executes a bash command and returns its output.

- {{CWD_BEHAVIOR}} {{CD_PREFERENCE}}

- Command output is displayed to you, not reliably to the user.
- timeout is in milliseconds: default {{DEFAULT_TIMEOUT_MS}}, max {{MAX_TIMEOUT_MS}} for a foreground command.
- run_in_background starts a managed background command. Use Read on its output path. Use TaskStop to stop it. Foreground timeout does not limit its lifetime.

- Command output is limited to {{MAX_OUTPUT_CHARS}} characters, retaining its beginning and end when truncated.
```

The complete file includes Git instructions. Sonnet includes extra command advice. The inner model file includes the corresponding static system
prose and `{{CWD_BEHAVIOR}}`. The outer template owns the separate environment,
workspace, task and access placeholders.

The three numeric helpers return effective values using the same rules as
execution, not formatted instruction paragraphs. Explicit `str(...)` adapts
numbers to the template's string bindings. The tool implementation and its
fallback compiler share the value calculations. No helper is named
`*_guidance` or responsible for choosing model-specific prose.

For other tools, put complete descriptions/templates and input descriptions
in the generic maps. Independent capabilities, such as Read's image support,
can select inline fragments. Use value helpers only for actual derived values,
such as effective file-size or page-window limits. An entirely static
instruction is loaded directly with `${file:...}` and needs no `$template`.

Generation may share maintained source text to avoid authoring duplication,
but the configured assets must present complete readable instructions.
Retain installed resources and a clear maintained source for edits. Do not
move fragmentation into a runtime assembly step that hides the complete
selected instruction from users.

The shipped `tool_schema_overrides` map is empty. A session edit stores the
edited fields and retains any other stored edits. For example, the following
edit changes one input description.

```json
{
  "tool_schema_overrides": {
    "Bash": {
      "parameter_descriptions": {
        "command": "Execute a shell command in the connected workspace."
      }
    }
  }
}
```

Removing this edit reveals the current configured default. A literal
description override is final text.

```json
{
  "tool_schema_overrides": {
    "Bash": {
      "description": "Use this tool to execute shell commands."
    }
  }
}
```

A trusted configuration file can also define a template-valued override.
This example uses the plugin namespace declared in the mixin. A session
or request supplying this JSON as override data cannot execute its code.

```json
{
  "tool_schema_overrides": {
    "Bash": {
      "description": {
        "$template": "Execute shell commands. Foreground timeout defaults to {{DEFAULT_TIMEOUT_MS}} milliseconds.",
        "variables": {
          "DEFAULT_TIMEOUT_MS": {
            "$code": "str(instructions.effective_default_timeout_ms(CONFIG))"
          }
        }
      }
    }
  }
}
```

Do not automatically run literal replacements through the tool's private
compiler. A tool-owned template and generic override can coexist because each
has an explicit input, rendering step, and precedence.

Allow configuration to control tool availability and descriptions of existing
inputs. Text overrides do not create parameters, change their types, or
implement new execution behavior.

Use semantic names when unambiguous and a qualified identity for duplicate
names. Define nested input paths and field-level override/reset behavior
before implementation. Account for the configuration resolver's top-level
override replacement behavior rather than silently changing the global merge
contract.

Extend the interop editing boundary for supported formats, including
Anthropic-native tools, OpenAI chat function tools, and Responses function
and custom tools. Tools without JSON parameter fields still have inspectable
descriptions; explain their editability accurately.

Provide a read-only inspection action through existing action/display
facilities. It must report contributing identity, available/effective/gated
state, original and effective descriptions, inputs and editability, and active
overrides. Inspect the final prepared policy result. Distinguish original
schema representation from a provider-converted view; use production
conversion when presenting a wire preview.

Inspection must not call a model or save/change the session. Normal tool
preparation or discovery may be needed to obtain the catalog; do not replace
it with a test-only catalog or execute user tool calls to inspect schemas.

## Execution plan
Status: Approved

Two end-to-end stages deliver the requirements. Stage 2 depends on Stage 1.
Specifications, code, tests, and current documentation stay within the stage
that owns the result. Creating specifications is not a separate delivery
stage. The user approved this plan on December 12, 2026 and subsequently
authorized execution. Stage 1 is complete. The user approved proceeding with Stage 2 after the design update.

### Stage 1 — Working Claude tools, schemas, and instruction profiles

**Deliverable:** the existing application can run the updated Claude tools,
switch models, override flat instruction settings, and send the selected
prompts and supported schemas. This works without the new runtime-value
syntax or Tool Schema Control.

Approach:

1. Reassess the recorded baseline and relevant current source. Read owning
   package guidance. Draft the Claude instruction specification at the
   approved location below and resolve Stage 1's material behavior choices.
2. Extend the investigation harness only as needed to establish native behavior
   for new parameters. Use isolated CLI config/workspaces and normalized
   captures. Existing fixed-response captures are not execution evidence.
3. Add maintained instruction assets, importable pure helpers, and flat
   description/parameter/guidance configuration in the existing package.
   Keep defaults accurate for images, cwd settings, timeouts, and output caps.
4. Implement `Read.allow_large`, `WebFetch.offset`, and `Grep.-o` in the owning
   tools/shared engines. Add Bash's output policy without losing command
   status or cwd metadata.
5. Wire explicit Sonnet base values and model profiles into shipped config.
   Preserve provider request/reasoning rules and the existing system-message
   feature. Keep non-Claude consumers working with the shared defaults.
6. Complete the stage's tests, packaging checks, and consumer documentation.
   Record the delivered state and evidence before proceeding to Stage 2.

The decisive connection check is the local backend integration consumer at
`packages/frontend-sdk/src/integration/__tests__/backend.claude-instructions.integration.test.ts`.
It must use public backend HTTP APIs and the production frontend
`RestAgentBackend`/transport, with a real Python backend and recording upstream
HTTP servers replacing only external provider services.

Exercise direct Anthropic and OpenRouter-style requests, session model changes,
instruction overrides, representative real tool execution, and a non-Claude
consumer of the default profile. Observe the actual outgoing prompts/schemas
and returned tool results. The test must not supply the expected rendered
instructions, replace the production schema adapter, or call internal routes.
Add a package script named `integration:claude-instructions` so the decisive
check has an exact invocation:

```bash
npm --workspace @crystal-lattice/frontend-sdk run integration:claude-instructions
```

Package-level tests prove the individual new tool behaviors, pure helper
composition, and output cap. The integration check proves that the production
application actually selects and sends them.

**Stage exit:** Stage 1 is independently usable, its requirement evidence is
recorded, its current documentation is accurate, and no placeholder settings
require Stage 2 to become functional.

### Stage 2 — Generic runtime values and Tool Schema Control

**Deliverable:** shipped defaults directly author editable instruction content
in generic schema settings, calculate only dynamic bindings through shared
plugin helpers, and inspect/control effective tool schemas through existing
application surfaces.

Approach:

1. Establish regression cases for the [existing mechanisms](#existing-mechanisms-to-correct-in-stage-2).
   Consolidate static loading, preserve literal boundaries across documents
   and fix nested per-key merge handling. Resolve the outstanding compatibility
   and public decisions before implementing the affected behavior.
2. Extend the [single effective resolver](#one-owner-for-each-evaluation-order),
   `resolve_request_config()`. Reuse the feature's Python loading, export
   and raw expression primitives in a shared utility.
   Keep the feature's string conversion, metadata handling, UI callbacks and
   legacy sequencing local. Add trusted definition traversal, named modules,
   typed results, one-pass templates, path diagnostics and optional bounded
   memoization. Keep Core independent of `agent_app`. Exercise requests,
   settings, actions, inspection and tool-loop refresh through this resolver.
3. Add format-aware immutable schema editing and the generic
   `tool_schema_control` feature package. Implement defaults, explicit
   overrides, availability policy, and read-only inspection through the
   real catalog/policy pipeline.
4. Extract shared pure value calculations from the existing plugin helper
   module. Use names such as `effective_default_timeout_ms`,
   `effective_max_timeout_ms`, and `effective_output_limit_chars`; return
   values and reuse the same rules in execution and fallback compilation.
   Adapt numbers explicitly when string template bindings need them.
   Produce complete model instruction files with the static command, Git,
   background and model-specific prose included. Adopt the stable Codex-style
   outer template with a `CLAUDE_INSTRUCTIONS` variable and separate dynamic
   sections. Keep the existing feature responsible for system-message history.
   Reuse one complete file for genuinely identical profiles. Independent
   options select small inline fragments through separate configuration
   overlays, not a cross-product of whole files.
   Migrate these selections and input descriptions into generic settings for
   the nine tools, retaining explicit Sonnet defaults and current provider
   rules. Do not fetch content from Stage 1 text-customization keys, introduce
   a forwarding helper, or generate instruction prose in value helpers.
   The generic path must work for tools with no per-tool description keys.
   Demonstrate literal session edits and trusted template-valued policies.
   Verify paths and resources in installed and bundled layouts.
5. Verify typed values, placeholder boundaries, model switches, session
   edits and resets, inspection and outbound schemas. Publish consumer
   documentation for the completed capabilities.

The decisive connection check is at
`packages/frontend-sdk/src/integration/__tests__/backend.tool-schema-control.integration.test.ts`.
Use the production backend adapter, public configuration/action/request APIs,
the real feature plugin and interop conversion, and recording upstream HTTP
servers. Compare inspected and sent descriptions, exercise availability and
input overrides, and reset one edit after a model change without freezing
unrelated defaults. Assert read-only inspection leaves session content and
modification state unchanged and makes no upstream model request.
Use `SessionSettingsController` and `RestAgentBackend` to compare base,
effective and inspected values with the recorded request. Exercise stored
overrides, reset and a one-request override that does not persist. Switch
Sonnet → Opus → Haiku → Sonnet across a session reload. Check the retained
outer template, explicit user system precedence and the model text sent.
Exercise independent option selections across the model profiles. With two
binary options, verify all four effective combinations while the selected
complete-file paths depend only on actual model differences. Check the cwd
fragment agrees between tool and system-message consumers and limits agree
with actual execution. Verify the selected asset presents complete model
instructions and inspection agrees with the rendered result.
Add a package script named `integration:tool-schema-control`:

```bash
npm --workspace @crystal-lattice/frontend-sdk run integration:tool-schema-control
```

**Stage exit:** the generic path is usable without new frontend grouping;
complete model instructions are readable/editable together, independent
options do not multiply whole files, value calculations are shared with
execution/fallbacks, Stage 1 behavior is preserved, and configuration/inspection
are documented. This does not complete the historical grouped-editor
requirements.

### Implementation decisions and open questions

Approved direction:

- Mostly flat execution settings, explicit Sonnet defaults, configuration-owned
  model selection, shared pure helpers, and the existing system-message behavior.
- Stage 1's flat text settings were the first usable delivery. Stage 2 authors
  complete model instructions and input descriptions directly through generic
  maps. Static model variations are included in those complete files.
- Independent options such as cwd persistence choose small inline fragments.
  They do not select copies of whole templates for every option combination.
- Helpers calculate effective values, not guidance/instruction paragraphs;
  names describe returned quantities. Git prose is static. Numeric limits and
  genuine environment facts can be dynamic.
- Compact `$code`/`$template` operands and a direct `$runtime` namespace-to-file
  mapping. Reference the plugin's helper file directly; no forwarding file or
  separate configuration-reference operator is needed.
- One static loading sequence and one effective resolution sequence. All
  variants and consumers share the latter. Only trusted definitions can
  supply executable expressions or helper files. Session and request values
  participate in selection, computation inputs and final data precedence.
- Use `CONFIG` with structural operand evaluation, no automatic cross-setting
  computation and optional bounded `memoize_on` reuse. Persistence stays
  with consumers. The stable outer system template follows the Codex layout.
- Generic rules belong in specifications. This task preserves the standalone
  concrete application, helper responsibilities, assets, migration, and checks.
- Two complete stages, with the working Claude update in Stage 1.
- Generic backend/configuration and inspection in Stage 2; grouped frontend
  controls remain outside this task.
- No new Claude tools package, request-values registry, metadata bridge, or
  publication hook.

Resolved and remaining material choices:

1. **Native parameter behavior and local limits — resolved in Stage 1.**
   Native probes and execution tests establish Read, WebFetch, and Grep behavior.
   The configured existing file-size budget bounds large full reads; no
   separate 1 MiB policy was introduced.
2. **Bash truncation and artifacts — resolved in Stage 1.** Honor the configured
   character limit with a bounded head/tail result and omission marker, preserve
   cwd/status first, and create no new persistent foreground-output artifacts.
   Stage 1 evidence records the tested result boundary.
3. **Runtime and compatibility.** Escape a declared placeholder with a
   backslash. Errors include the configuration path and omit Python exception
   contents. Legacy system-message script and file sources must come from
   trusted configuration. Stored settings can be read and removed without
   first running invalid definitions. Existing Stage 1 outer prompts use their
   introduction slot to display the current model text. Explicit user messages
   keep precedence. `null` cwd persistence uses the tool default of true. The
   existing settings UI retains its `rule` attribution for derived values.
4. **Schema identity and edit paths.** Use a unique semantic name or a
   qualified `plugin_name` and `tool_name` selector. Simple keys select
   top-level inputs, and JSON Pointers address nested schema nodes. Inactive
   entries are reported. Unsupported edits and ambiguous targets raise errors.
5. **Explicit edits and reset.** Retain whole-map replacement for session
   and request settings. Removing the last stored edit restores configured
   values. Model-sensitive defaults remain separate from literal edits.
6. **Inspection.** `inspect_tools` uses real request preparation and returns
   structured `tools`, `provider_tools` and `inactive` fields and a readable
   display. Provider-managed definitions expose only public schema fields.

### Documentation

The user approved the need, ownership, scope, and smallest proposed file set
for these specifications as part of this handoff. Draft each within its owning
stage before the affected implementation; no additional placement approval is
needed if this scope remains unchanged.

| Stage | Specification | Owner and behavior |
|---|---|---|
| 1 | `plugins/claude-tools/docs/development/specifications/configurable-instructions.md` | Claude instruction settings, defaults, helpers, assets, and updated callable/output behavior. |
| 2 | `core/python/docs/development/specifications/configuration-runtime-values.md` | Generic evaluation order, typed operands, trusted sources, literal boundaries, optional memoization and diagnostics (CRV-001 through CRV-005). |
| 2 | `plugins/tool-schema-control/docs/development/specification.md` | Generic schema policy, identities, editing, reset, and inspection. |

Keep one substantive page per specification and concise live requirement
states. The generic pages define reusable semantics with isolated examples
and expected results. The concrete Claude defaults, model profiles, helper
file/functions, and migration belong in this task, which remains standalone.
Add separate pages only when they help readers. Use stable
capability IDs and separate implementation, verification, and documentation
states; link them from this task without creating a competing live contract.

The existing configuration-composition specification remains authoritative for
merges and variants; link the runtime-value specification and explain their
boundary. The existing system-message plugin documentation remains
authoritative for its consumer behavior.

Stage 1 consumer updates belong in the Claude package README/focused docs,
application configuration/system-message guides, and affected instruction
investigation notes. Stage 2 adds the new plugin's README, configuration
runtime-value guidance, and shared plugin-author documentation only for any
genuinely shared interop editing contract. Link new pages from nearby indexes
or READMEs.

Read `docs/development/documentation.md` and
`docs/development/crystal-lattice-documentation.md` before material documentation
work. Specifications may describe targets; current user/developer docs must
describe delivered behavior. Do not publish unimplemented Stage 2 settings as
current Stage 1 guidance. Keep generated site trees untouched and use maintained
sources and normal generators for publication.

### Task checklist

- [x] Execution plan approved by the user on December 12, 2026.
- [x] Stage 1: draft the Claude specification and resolve its material choices.
- [x] Stage 1: capture required parameter behavior and implement the tools,
  output policy, instruction assets, and pure helpers in existing packages.
- [x] Stage 1: deliver explicit Sonnet defaults, model-selected prompts and
  schemas, and working non-Claude consumers in shipped config.
- [x] Stage 1: complete decisive integration/package/packaging verification,
  current documentation, and record the independently usable delivery.
- [x] Stage 2 design review: revise the two generic specifications and this
  standalone use case to the agreed direct-content/dynamic-binding design.
- [x] Record the shared resolver, trust boundary, optional memoization,
  stable system template and proposed corrections to existing mechanisms.
- [x] Stage 2: record public evaluation, identity, inspection,
  and override/reset decisions.
- [x] Reproduce the loader and nested merge issues in regression tests,
  consolidate static loading and implement the existing-mechanism fixes above.
- [x] Verify a single effective resolver across requests, settings, actions
  and inspection, including isolated cache reuse and data-only overrides.
- [x] Stage 2: deliver shared runtime evaluation and the Tool Schema Control
  backend, consuming the Stage 1 helpers through installed-package paths.
- [x] Stage 2: complete decisive inspection/request integration, preserved
  system-message behavior, current documentation, and requirement evidence.
- [x] Complete the task lifecycle notes after execution, retaining unresolved
  or deferred scope explicitly.

### Requirement verification

This table maps decisive checks. Implementation and completion notes record
the results and the exact boundaries exercised.

| Requirements | Decisive evidence |
|---|---|
| R1, R2 | Retain Stage 1 model and provider coverage. Stage 2 uses the public backend and SDK to compare inspected and recorded prompts across model switches and reload, a non-Claude Sonnet default, a stable outer template and explicit user messages. |
| R3 | Stage 1 evidence proves its flat settings. Stage 2 public integration selects complete model instructions through generic maps, chooses independent option fragments inline without multiplying files, and authors input descriptions directly. Value helpers load from the plugin, without Stage 1 text-setting lookups or per-tool description-settings APIs. Test model/option combinations and confirm effective limits against execution. |
| R4 | Real filesystem/shell/search and HTTP-backed WebFetch behavior tests prove new arguments and pagination/cache behavior. Bash emits over-limit success/failure output and retains correct exit/cwd information. The Stage 1 integration invokes representative implemented tools through the normal tool loop. |
| R5 | Public resolver tests cover typed results, numeric-to-string bindings, selection with session and request inputs, masked and unselected code, literal boundaries, isolated memoization and invalidation on input or helper changes. Compare application and packaging loads. Verify settings, inspection and sends use the same selected results through real consumers. |
| R6 | Stage 2 public action/request integration proves effective inspection, configured gating, description/input edits, supported interop formats, and non-mutating inspection. Inspect actual policy results and production-converted requests. |
| R7 | Stage 2 integration distinguishes tool defaults, trusted configured templates, literal session edits, model changes and reset. Verify per-key replacement and partial overlays. Check that overrides, loaded text, literal braces and computed results cannot introduce execution. |
| R8 | Source/dependency inspection plus real consumers demonstrate shared pure computation, isolated explicit inputs, the existing Claude package, and absence of a new publication path. |
| R9 | Record Stage 1 evidence and current documentation before Stage 2 begins. Stage 1 has no dependency on proposed generic nodes or the new plugin; Stage 2's production consumers preserve its behavior. |

Unit/component tests should cover distinct local failure modes without
duplicating each integration assertion. Native CLI investigations justify
compatibility claims; the new product's public-boundary tests justify delivered
behavior. Hosted/native checks that require access must be enabled deliberately;
record unavailable checks and exposed gaps rather than weakening them.

### Additional implementation verification

Use focused commands appropriate to the stage. These existing fast suites are
supporting regression checks:

```bash
pytest core/python/tests/test_application_config_composition.py core/python/tests/test_config_env_substitution.py core/python/tests/test_config_includes.py -q
pytest plugins/claude-tools/tests -q -m 'not integration'
pytest application/python/tests/test_claude_system_message_helpers.py -q
pytest application/python/tests/test_default_config_effective_agent_configs.py -q
pytest plugins/feature-system-message/tests -q
```

Stage 2 adds focused resolver and policy tests and the two SDK consumers.

```bash
pytest core/python/tests/test_config_runtime_values.py -q
pytest plugins/tool-schema-control/tests -q
npm --workspace @crystal-lattice/frontend-sdk run integration:claude-instructions
npm --workspace @crystal-lattice/frontend-sdk run integration:tool-schema-control
```

Verify installed wheel/bundle resources and helper imports, including isolated
plugin loading. Changes to shared search or shell engines must exercise an
existing non-Claude consumer as well. Keep shared integration infrastructure
type-checkable and verify an existing consumer if it changes.

Run relevant lint, formatting, and type checks for changed code, plus
documentation/link/build checks for changed claims. Broaden provider checks
when the actual change affects shared request or default-config behavior.
Do not treat skipped tests, collection failures, or teardown errors as passes.

## Implementation Notes

- **Execution started December 12, 2026.** Work is isolated in
  `/Users/ferenci84/Dev/Mine/ai-agent-platform-worktrees/claude-instructions`,
  based on `6a684f19`, with a dedicated environment at
  `/tmp/claude-instructions-venv`. Shared checkout changes, especially default
  configuration and Codex model updates, must be preserved when integrating
  this work. No implementation commit is requested at this point.
- **Approved Bash policy:** honor `max_output_chars`, retain head and tail with
  an omission marker, preserve exit status and cwd metadata, and introduce no
  new persistent foreground-output artifacts. Existing background files keep
  their lifecycle.


### Stage 1 delivery

- Implemented flat instruction/template/input-description settings and overrideable
  guidance for all nine standard tools, explicit Sonnet defaults, and Opus/Haiku
  profiles. Pure public helpers are used by both the tool compiler and the real
  system-message tool-usage helper. No values registry or metadata bridge exists.
- Added real execution for `Read.allow_large`, `WebFetch.offset`, and `Grep.-o`.
  The existing configured `max_file_size` bounds large full reads; no new 1 MiB
  policy was introduced. Bash returns bounded head/tail output after extracting
  status/cwd and creates no new foreground output files.
- Recorded 12 deterministic native CLI tool-input probes under
  `plugins/claude-tools/investigation/fixtures/tool-inputs/`. The public capture
  and asset generators are maintained sources for the normalized fixtures and
  packaged defaults. Private config and credentials were not used.
- Fixed an actual Anthropic request-boundary defect exposed by the SDK test:
  the provider now consumes the existing rendered request-only messages channel
  when serializing system/messages. Stored history remains a template. Reserved
  framing fields are also protected from `extra_body` replacement. System-message
  stability/model-switch logic was not changed.
- Shared-engine regression checks exposed single-file count parsing and
  case-insensitive glob-discovery defects; fixed those and covered ripgrep/Python
  matching and the advertised multi-glob filters.
- Verification: 223 Anthropic/auth fast tests; 197 Claude/shared-search/profile
  tests; 25 existing application helper/config tests; one production SDK/backend
  integration; and one real HTTP WebFetch paging/cache integration passed
  (447 total). The SDK test covers both provider adapters, three model profiles,
  a non-Claude default, input/guidance edits, real Read/Bash execution, and the
  configured Bash cap. Native probes are additional evidence, not hosted model
  tests. Installed-wheel imports and a real tool consumer pass.
- Ruff, focused Pyright, and a focused TypeScript check of the new SDK consumer
  plus its real production dependencies pass. The broad SDK TypeScript check
  fails in existing unrelated test files (`restBackend.idempotency.test.ts`,
  session contract/filter tests, `uiEffects.test.ts`, and `richUi.test.ts`);
  no failure was reported for the new integration consumer or harness.
- Stage 1 specifications and current documentation are delivered. The two
  Stage 2 specifications have concrete proposed contracts at the approved paths;
  they are explicitly not implemented. Review is needed for runtime node shapes,
  escaping/types, schema selectors/input paths, and override/reset semantics
  before implementing those provisional public contracts, as required by the
  execution plan. The optional Stage 1 human usability review is not counted as
  completed or as automated evidence.

### Shared-checkout integration and review gate

- Integrated Stage 1 and the proposed Stage 2 specifications into the shared
  checkout using three-way merges against `6a684f19`. Preserved concurrent
  Codex `gpt-6.3-astra` configuration changes and unrelated work. Only this
  task's own earlier progress notes needed explicit reconciliation.
- Reran the decisive SDK/backend integration and the shipped-profile config
  test from the shared checkout; both pass. No implementation commit or live
  personal-config rollout has been performed.
- Normal documentation preparation/build succeeds. It reports unrelated
  bridge/shared-plugin link warnings; none references the newly authored
  instruction or runtime-value pages. Generated site trees were changed only
  through the maintained build command.
- Stage 2 review artifacts are
  `core/python/docs/development/specifications/configuration-runtime-values.md`
  and `plugins/tool-schema-control/docs/development/specification.md`. Their
  review sections identify the provisional public decisions. Stage 1 is usable
  now; Stage 2 implementation is pending that focused approval, rather than a
  new approval of the already settled architecture.

### Agreed configuration and documentation refinement

- The user approved the representative Stage 2 configuration after clarifying
  that generic schema settings directly contain templates, static text/file
  bindings, and input descriptions. Code executes shared pure calculations
  for dynamic bindings; it is not a proxy for tool-specific text settings.
- `$runtime` directly maps namespace names to helper paths in the plugin.
  `$code` directly contains an expression; `$template` directly contains the
  template input with a sibling `variables` operand. Typed results are
  validated at their consuming position. No `$ref` operator or configuration
  forwarding file is needed.
- The two specifications now teach generic semantics through isolated
  examples with resolved results. This task carries the complete Claude
  application, migration, and verification plan. R3 retains its Stage 1
  evidence and is incomplete again because the clarified Stage 2 authoring
  outcome has not yet been implemented.
- Stage 1 was committed as `b2a7b0cd` (`Configure Claude instructions`).
  This refinement changes documentation only; the focused helper exports,
  generic runtime, and Tool Schema Control implementation remain pending.
- Documentation verification: all 14 JSON examples across the three revised
  files parse; code-expression syntax, local links, and required execution-plan
  headings pass. The existing variant resolver selects the expected tool and
  system-message bindings for Sonnet, Opus, Haiku, and a non-Claude control.
  Referenced plugin/asset paths exist and template placeholders have bindings.
  The normal documentation build succeeds with unrelated shared-plugin link
  warnings. These checks do not claim execution of the unimplemented runtime.

### Whole model instructions and independent option fragments

- The user clarified the asset boundary: model variants select complete
  instructions, including their static model-specific command/Git/background
  text and system-message additions. Independent options select small inline
  fragments; two binary options do not require four whole files per model.
- The representative configuration now selects complete Bash/system templates,
  keeps cwd behavior as a literal inline variant, and shows a plain file-loaded
  Glob description. It no longer selects model-specific static paragraphs
  through separate bindings.
- Proposed helpers are named for returned values:
  `effective_default_timeout_ms`, `effective_max_timeout_ms`, and
  `effective_output_limit_chars`. They return effective numbers shared with
  execution; template bindings perform explicit string conversion. Helpers
  do not generate instruction paragraphs or have `guidance` names.
- Complete profile assets are planned Stage 2 additions. The earlier asset-path
  verification describes the preceding example, not existence of these new
  complete files. Stage 1's implemented settings/helpers remain recorded as
  historical delivery evidence; this change edits only this task.
- Task verification: five JSON examples parse, expression syntax and
  value-based helper names pass, local links resolve, and required plan
  headings remain valid. The existing resolver passes eight model/cwd
  combinations: Sonnet, Opus, Haiku, and a non-Claude control each with
  persistence enabled/disabled. The cwd fragment changes in both consumers
  while the selected model-template paths and numeric bindings remain intact.
  Planned complete assets are explicitly marked as not yet created.

### Effective configuration design review

- The user agreed to the Codex-style stable template, trusted definitions
  with override-aware selection and inputs, shared resolution, structural
  evaluation and optional memory-only memoization. Keep fixes to established
  mechanisms in this task. The [runtime specification](../core/python/docs/development/specifications/configuration-runtime-values.md)
  owns the generic semantics.
- Pre-implementation probes covered retained templates, session export and
  import, Kimi's reference time, per-key merge behavior, root versus included
  placeholders and the settings HTTP API. The 46 existing configuration tests
  passed alongside those observations. The new regression cases and Stage 2
  implementation remain pending.
- The revised example passed selection checks for Sonnet, Opus, Haiku and a
  non-Claude control with both cwd modes. The outer template stayed fixed,
  the two inner file selections followed the model and both cwd bindings
  agreed. All 16 JSON blocks across the task and generic specifications
  parsed. Python syntax, local links, anchors and plan structure passed.
  The documentation build passed with unrelated link warnings. These checks
  exercised existing selection and did not execute proposed runtime nodes.

### Stage 2 implementation

- Committed the reviewed design as `11b5d09d`. Reproduced the broken nested
  replacement and document loading before changing code. Application startup
  and packaging now use `load_config_documents()` and session callers use the
  effective resolver. The first focused run passed the loader and expression
  tests. Named helper files and expressions share primitives with the existing
  system-message feature.
- Two legacy system-message integration failures reproduced on the design
  commit. Their unsaved user messages conflicted with session reconciliation.
  The tests now save input before sending and exercise the current shipped
  provider IDs, model text and mixins with the echo provider.

- Implemented trusted expression and template resolution, application-scoped
  memoization, per-key replacement, native schema editing and the read-only
  `inspect_tools` action. Both SDK integrations passed with local recording
  endpoints. The nine tool profiles now select complete files, independently
  varying cwd and cd wording. Legacy outer templates use the retained
  introduction slot to display the current model instructions once.
- The full application run exposed a packaging path that bypassed the loader
  and lost the filenames of expanded Markdown references. The binary and
  cloud packaging analysis now shares the loader and captures those paths.
  The staging test resolves all three model profiles from staged resources.

- Session and request overrides remain data. The legacy script guard also
  covers file providers and conditions. Earlier saved overrides can be reset
  without executing them. Base and effective endpoint handlers now share one
  session input lookup, and duplicate base/schema routes were consolidated.
- The default-config integration fixtures now follow the shipped agent models,
  native versus client web tool enablement, opt-in main-search flag, status
  icons and pin default. The echo provider receives messages and the tests
  supply placeholder credentials locally. Build verification used temporary
  modern setuptools and wheel packages without upgrading the shared venv.

## Completion Notes

Completed December 13, 2026. The reviewed design was committed as `11b5d09d`.
The subsequent Stage 2 implementation is in the shared working tree.

- **R1–R4.** Shipped Claude and non-Claude consumers select complete profile
  assets through the stable system-message wrapper and nine generic schema
  entries. The profile tests cover independent cwd and cd choices, null,
  numeric limits and previous templates. Both SDK integrations exercised the
  public HTTP backend and provider adapters against local recording servers.
  They verified model changes, user prompts, input edits and real Read/Bash
  execution. Local HTTP WebFetch continuation also passed.
- **R5–R8.** Resolver tests cover trusted inputs, typed values, one-pass
  templates, includes, per-key merge, masking and isolated memoization.
  Tool Schema Control tests cover supported formats, selectors, pointers,
  conflicts and gating. SDK inspection matched recorded Anthropic and
  OpenRouter schemas, including injected web tools and an `extra_body`
  override, with unchanged session history and modification time. The
  generic evaluator introduces no shared plugin state or publication API.
- **R9.** The previous Stage 1 delivery remains available independently.
  Stage 2 ships consumer guides, current specifications and verified package
  resources. Four built wheels imported in isolated Python and produced a
  real configured Bash schema. The cloud staging test loaded all three
  profiles with staged resources. No deployment was performed.

Verification included 689 core passes with one expected failure, 698
application passes with one Windows-only skip, 43 targeted profile and bundle
checks, 189 Claude tool tests, 47 system-message tests, 11 Tool Schema Control
tests, 437 SDK tests, both SDK integration commands, and 1,085 fast tests across
Anthropic, OpenRouter, OpenAI Responses and the reference provider. Some runs
overlap. Focused Python and TypeScript checks, Ruff and the documentation
build passed. The site build reports unrelated link warnings. The optional
shared tool compatibility run reported 179 passes and a platform skip, with
async subprocess cleanup warnings. It is not counted as clean verification.
Hosted inference, Windows-only behavior, production rollout and the grouped
frontend editor were outside this delivery. Memoization is bounded in memory.
Persistent prompt facts remain consumer-owned.

## Post-completion follow-up

The approved follow-up builds on `3aa1cf9df`. It supersedes the nine-entry
configuration example above for the shipped profiles. Keep each stage usable
and commit it separately. Personal configuration migration awaits a separate
request.

### Follow-up requirements and progress

- [x] **F1.** Separate Claude system and tool mixins with defaults beside
  their variants. Configure only fields that vary by model and retain the
  existing Anthropic settings and all five agent profiles.
- [x] **F2.** Show the selected session's effective schemas as readable YAML-style
  text through the existing read-only action on mobile and desktop.
- [x] **F3.** Expose that same inspection through `tools --session ID` with
  text and JSON output, and `/tools` in the terminal, including a new unsaved
  session. Preserve application commands and session isolation.

### Follow-up stage 1 — Simplify configuration

`claude_system_message` owns the `CLAUDE_INSTRUCTIONS` template and
`claude_tool_schemas` owns `tool_schema_defaults.Bash.description`. Each
contains its own nested `$variants` so composition never replaces another
mixin's array. Sonnet is the explicit fallback, Haiku shares its Bash file,
and Opus selects its own. The provider references `anthropic_model_variants`.
The captured standard and eager schemas differ across the three 5.5 models
only in the Bash description. All parameter text and other tools now come
from the contributed schemas, including their current timeout, background,
image, size, date and pagination wording.

F1 verification passed with 30 application checks covering the profiles,
provider rules and staged bundle, nine instruction asset checks, and both
SDK integrations against local recording endpoints. A model change selected
the expected Bash text while Read retained its contributed schema and no
policy attribution. The personal configuration remains unchanged.

### Follow-up stage 2 — Inspect effective schemas

Stage 1 landed in `5801fa7af`. The `inspect_tools` session action now uses
PyYAML's safe dumper with literal multiline text and no cross-tool aliases.
Each advertised tool has a nested `schema` to keep provider definitions
separate from name, plugin and format metadata. Only compact unavailable and
inactive lists accompany the schemas. The structured response stays intact.

F2 passed 12 plugin tests and the local HTTP SDK integration. The latter
discovers the action through the shared mobile and desktop action selector,
checks both host display policies, and compares the provider view to recorded
requests. This exercises the shared frontend contract, without native visual
testing. Focused Python and TypeScript checks passed. The full SDK type check
reports errors in unrelated files including `restBackend.idempotency.test.ts`.

### Follow-up stage 3 — Session commands

Stage 2 landed in `5eae3c8ad`. The plugin declares a session CLI command and
a slash command bound to the existing `inspect_tools` action. The session
catalog combines application and active core contributions and checks routes,
action owners and conditions. The CLI uses the local runtime and accepts
`tools --session ID` or `tools --session ID --format json`. JSON is the action's
`data` object. `/tools` uses the active session. In-memory actions require an
explicit read-only declaration and cannot save an unsaved terminal session.

F3 verification passed with 195 application tests, 693 core passes and one
expected failure, plus 12 Tool Schema Control tests. Coverage includes real
CLI subprocesses, terminal help and completion, switched and disabled tools,
missing and duplicate selectors, collisions, and rejection of mutating actions
on unsaved sessions. The HTTP SDK integration compared the CLI and UI action
on the same saved session with the next request recorded by local Anthropic
and OpenRouter endpoints. It exercised model selection, a literal override,
gating and provider-added tools. Neither inspection path requested inference
or modified the session.

Ruff, focused Pyright, and focused TypeScript checks passed. Broader Pyright
and SDK type checks still report pre-existing errors. A comparison with the
pre-follow-up checkout found no new diagnostics. Native visual testing and
hosted inference were outside this verification. Personal configuration
migration remains deferred by request.
