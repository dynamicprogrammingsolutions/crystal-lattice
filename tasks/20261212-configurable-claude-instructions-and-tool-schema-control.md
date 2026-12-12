# Configurable Claude instructions and tool schema control

Deliver model-selected tool instructions and system messages in the existing
Claude tools package, then make the working instruction composition reusable
through generic configuration runtime values and a Tool Schema Control feature
plugin. Keep this as one task with two usable delivery stages.

The user approved this task's scope, structure, and staged handoff on December
12, 2026, then approved the execution plan and requested a commit of the session's
work. The plan is Approved. The user authorized implementation on December 12,
2026; Stage 1 is complete and Stage 2 contracts are ready for review.

## Requirements checklist

- [x] **R1 — Model-selected instructions.** Model-specific tool instructions
  and system-message sections are selected through configuration `$variants`.
  Changing the model updates effective instructions using the existing
  system-message feature.
- [x] **R2 — Explicit Sonnet defaults.** Sonnet instructions are the tool
  defaults and are also explicitly configured. Other models using the Claude
  tools receive those defaults unless configuration selects an alternative.
- [x] **R3 — Flat, overrideable instruction settings.** Instruction settings
  use mostly flat keys, including `bash_description_template`,
  `bash_parameter_descriptions`, and independently overrideable guidance where
  useful.
- [x] **R4 — Working updated tools and schemas.** The existing Claude tools
  provide the updated schemas and corresponding execution behavior, including
  `Read.allow_large`, `WebFetch.offset`, and `Grep.-o`; Bash honors its configured
  model-visible output limit.
- [ ] **R5 — Generic runtime configuration.** Generic runtime configuration
  supports typed computed values and explicit template rendering, sharing
  helpers with tool-owned compilation and system-message composition.
- [ ] **R6 — Tool Schema Control.** A generic feature plugin provides
  configuration-driven tool availability, tool-description overrides,
  input-description overrides, and inspection of effective schemas across
  supported schema representations.
- [ ] **R7 — Composition and placeholder boundaries.** Tool-owned compilation
  and generic overrides coexist with explicit precedence and placeholder
  handling. Literal text remains literal unless rendering or evaluation is
  explicitly requested.
- [x] **R8 — Existing package and data boundaries.** Use the existing Claude
  tools package and shared pure helpers, preserve state/context boundaries,
  and introduce no new tool-value publication mechanism.
- [ ] **R9 — Usable staged delivery.** Stage 1 is a working Claude tool,
  schema, instruction, and configuration update usable without Stage 2. Each
  stage ends in a documented, verified deliverable state.

## Scope and open questions

Included:

- The existing `plugins/claude-tools` package, its instruction assets and
  behavior fixtures, shared execution engines where needed, and shipped
  application configuration.
- Generic runtime-value evaluation owned by the configuration subsystem,
  consumed by system-message composition and Tool Schema Control.
- A new generic first-party plugin named **Tool Schema Control**, package
  `tool-schema-control`, plugin ID `tool_schema_control`.
- Headless configuration and inspection, with a read-only action using existing
  action/display facilities. Session overrides use the application's existing
  persistence mechanism.
- Focused specifications, consumer documentation, and verification within the
  stage owning each behavior.

Outside this task:

- A new Claude tools package, a request-values registry, a producer publication
  hook, or a tool-metadata bridge.
- Generic frontend grouping controls and the grouped rich editor. The backend
  must have usable identities and editable-field information for that later
  work, but this task does not deliver its frontend contract or renderers.
- New Agent, Monitor, ToolSearch, scheduling, or automatic-resumption runtimes.
  A captured schema is not an implementation of those capabilities.
- Native background-execution parity beyond truthful descriptions and applying
  the output policy to completed results.
- Production deployment, live personal-config rollout, or new software updates.
  Preserve unrelated in-progress changes and existing authentication settings.

There are no unresolved requirement questions at task creation. Remaining
public API and behavior decisions are identified in the proposed design and
collected under `Implementation decisions and open questions`. They are not
additional requirements or permission to invent unspecified behavior.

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

The current static loader resolves placeholders before mixins and variants.
`${file:...}` is a whole-value text loader. `$raw` currently unwraps during
static placeholder resolution. New runtime evaluation must deliberately
preserve literal protection across evaluation stages.

For the instruction values identified here, effective configuration and
existing inputs are sufficient. Cwd-persistence guidance, configured timeouts,
output-limit guidance, and model-selected command guidance do not require
access to another plugin's private state.

Tool state is separate from shared provider/feature state. Contexts are
constructed at different stages. Tool preparation is cached by effective
configuration. These are reasons to share pure computation for this work,
not reasons to add a mutable cross-plugin store.

References:

- [Configuration variants](../application/python/docs/configuration-variants.md)
  and [mixins](../application/python/docs/configuration-mixins.md).
- [Request configuration resolution](../core/python/agent_app/config.py)
  and [variant resolver](../core/python/agent_app/config_variants.py).
- [Configuration-composition specification](../core/python/docs/development/specifications/application-configuration-composition/index.md).
- [Tool preparation contract](../plugins/docs/tool-plugins.md).
- Historical UI investigation: `tasks/20260908-bash-cwd-and-tool-schema-transparency/020-tool-schema-transparency.md`.
  This is a background reference; its grouped frontend requirements are not
  delivered or marked complete by this task.
- Design conversation: session `bc10cb21-363a-4d24-ac8f-7a9a11e62c51`;
  messages 132, 160, 161, 182, 185, 190, 191, 196, and 197 contain the
  investigation, corrections, and final convergence. Earlier messages contain
  superseded proposals; the design below is the consolidated direction.

## Proposed design

The scope and two-stage direction are approved for this handoff. Public syntax
and decisions explicitly marked provisional below remain design proposals for
review before their implementation. Examples are target configuration, not
claims about settings already implemented.

### Ownership and responsibilities

| Component | Responsibility |
|---|---|
| Configuration and `$variants` | Select instruction text and ordinary execution settings from the effective model/configuration. |
| Existing Claude tool implementations | Own callable schemas, execution semantics, accurate default descriptions, and pure instruction-value helpers. |
| Existing system-message feature | Own system-message compilation, model-change behavior, and inspection. |
| Shared runtime evaluator | Evaluate explicit typed values and templates from effective config and existing context. |
| Tool Schema Control | Apply generic schema defaults, explicit overrides, availability policy, and effective-schema inspection. |

Model-name routing belongs in configuration. Tools consume the resolved
settings. All Claude-specific work stays in `plugins/claude-tools`; the new
package is a generic feature plugin, not another Claude tools implementation.

### Stage 1 configuration and shared helpers

Use mostly flat settings. Bash's initial instruction surface is:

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

The tool's default description compiler and a configuration-owned runtime
helper can both call the same helper. They receive explicit inputs and return
values. They do not communicate through mutation, a registry, descriptor
metadata, or another plugin's internal state.

Expose the helper through a deliberate importable package surface. Package
instruction resources so tool defaults work in installed distributions as
well as a source checkout.

### Model-selected system messages and assets

Preserve the existing system-message feature and its template/variable
contract. It must compile the selected model's instructions after a model
change. No new stability, template-pinning, or history-ownership mechanism is
needed.

Reuse existing section names such as `INTRODUCTION`, `WORKFLOW`,
`TONE_AND_STYLE`, `MEMORY`, `ENVIRONMENT_SECTION`, and `CONTEXT_MANAGEMENT`.
Common text and model addenda live in separate maintained Markdown files.
The illustrative paths below show a possible asset organization:

```json
{
  "system_message": {
    "$variants": [
      {
        "$when": {
          "model": "claude-opus-5-5"
        },
        "variables": {
          "INTRODUCTION": {
            "files": [
              "${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/harness-common.md"
            ]
          },
          "WORKFLOW": "",
          "TONE_AND_STYLE": "",
          "CONTEXT_MANAGEMENT": {
            "files": [
              "${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/context-management.md",
              "${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/2.1.346/opus-5.5-extra.md"
            ]
          }
        }
      }
    ]
  }
}
```

Replacing a file-backed variable with a plain empty string removes it.
Deep-merging `{"text": ""}` into a variable that still has `files` is
insufficient: the current normalizer prefers the file source.

The initial profile map distinguishes Sonnet 5.5, Opus 5.5, and Haiku 5.5
using the recorded differences. Older captured models may select their
recorded profiles explicitly. Other consumers retain the configured Sonnet
baseline. Preserve application-owned TASKS, AGENTS, delegation, and truthful
memory guidance.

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

Recommended Bash presentation is a bounded preview plus an omission marker.
Whether to preserve full foreground output in an artifact, and its location
and lifetime, is an open material decision. A model-visible result cap alone
does not prove bounded capture memory; describe and test the actual boundary.

### Stage 2 generic runtime values

Promote reusable evaluation/rendering mechanics into the configuration
subsystem. Providers, tools, and frontends should consume resolved values;
individual plugins should not implement separate parsers for new `$` controls.
Keep `agent_core` independent of the higher application layer when choosing
shared utility locations.

The evaluator receives explicit effective configuration and the existing
context available at its stage. Current instruction values use pure helpers;
there is no new publication lifecycle or late tool-produced dependency phase.

The proposed structured vocabulary is:

| Construct | Proposed role |
|---|---|
| `${file:...}` | Existing static text loading. |
| `$runtime` | Named helper modules/namespaces for an evaluation. |
| `$code` value | Explicit computation returning a typed value. |
| `$template` value | Explicit rendering with a template and bindings. |
| `{{NAME}}` | A placeholder inside an explicitly rendered template. |

Exact field names and escaping are provisional until the runtime-value
specification is reviewed. Initially prefer structured nodes over embedded
`${code:...}` expressions inside longer text.

The contract must make evaluation ordering and value ownership explicit:

1. Perform static loading, mixin/provider/agent composition, variant selection,
   and explicit overrides using their established semantics.
2. Evaluate selected runtime values needed by consumers, with explicit inputs.
3. Compose tool descriptions and system messages through the corresponding
   owning consumers.

Computed values may be strings, objects, arrays, numbers, booleans, or null
where the consuming setting permits them. Preserve values such as `false`
and `0`; do not inherit unconditional string coercion from prompt helpers.
Do not execute unselected branches.

Dependencies and cycles require deliberate handling. Runtime expressions
cannot bootstrap plugin topology or the model used to choose variants.
Loaded text, code source, native schema data, and computed results must not
be recursively reinterpreted as configuration directives. Define literal/raw
protection across all stages, one-pass placeholder substitution, and useful
configuration-path diagnostics.

System-message compilation remains owned by its existing feature. Extracting
shared evaluation mechanics must preserve its model-change behavior,
inspection semantics, and supported request-time helper inputs.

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
collection of tools. These maps are justified exceptions to flat instruction
keys. Keep model defaults separate from edited fields so reset can reveal
the current model's default.

The following is target Stage 2 syntax, not currently implemented:

```json
{
  "$runtime": {
    "modules": {
      "instructions": {
        "file": "${env:CONFIG_DIR}/system_messages/helpers/instruction_runtime.py"
      }
    }
  },
  "tool_schema_defaults": {
    "Bash": {
      "description": {
        "$template": {
          "text": {
            "$code": {
              "expression": "CONFIG['bash_description_template']"
            }
          },
          "variables": {
            "$code": {
              "expression": "instructions.bash_instruction_values(CONFIG)"
            }
          }
        }
      },
      "parameter_descriptions": {
        "$code": {
          "expression": "CONFIG['bash_parameter_descriptions']"
        }
      }
    }
  },
  "tool_schema_overrides": {
    "Bash": {
      "parameter_descriptions": {
        "command": "Run the command from the current working directory."
      }
    }
  }
}
```

A literal override is final text:

```json
{
  "tool_schema_overrides": {
    "Bash": {
      "description": "Use this tool to execute shell commands."
    }
  }
}
```

A template override requests rendering explicitly:

```json
{
  "tool_schema_overrides": {
    "Bash": {
      "description": {
        "$template": {
          "text": "Execute shell commands.\n\n{{CMD_GUIDANCE}}",
          "variables": {
            "CMD_GUIDANCE": "Prefer dedicated file tools when they fit."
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
authorized execution. Stage 1 is complete; Stage 2 implementation awaits review of its provisional public contracts.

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

The decisive connection check is a new local backend integration consumer,
planned at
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

**Deliverable:** configuration can compute typed values and render templates,
reuse Stage 1 helpers for generic schema policy, and inspect/control effective
tool schemas through existing application surfaces.

Approach:

1. Draft the runtime-value and Tool Schema Control specifications at the
   approved locations below. Settle the provisional syntax, evaluation,
   literal/escaping, identity, and override/reset decisions before coding
   those contracts.
2. Implement the shared evaluator at the configuration boundary, preserving
   core/application dependency direction. Migrate reusable system-message
   evaluation mechanics while preserving its existing consumer behavior.
   Do not add a runtime registry or plugin publication mechanism.
3. Add format-aware immutable schema editing and the generic
   `tool_schema_control` feature package. Implement defaults, explicit
   overrides, availability policy, and read-only inspection through the
   real catalog/policy pipeline.
4. Configure generic defaults using Stage 1's public helpers. Demonstrate both
   literal and template overrides. Add installed-package and application
   consumers so the helper import does not rely on a source-tree accident.
5. Verify typed values, placeholder boundaries, model switches, session
   edits/reset, inspection, and outbound schemas; publish current consumer
   documentation for the completed capabilities.

The decisive connection check is planned at
`packages/frontend-sdk/src/integration/__tests__/backend.tool-schema-control.integration.test.ts`.
Use the production backend adapter, public configuration/action/request APIs,
the real feature plugin and interop conversion, and recording upstream HTTP
servers. Compare inspected and sent descriptions, exercise availability and
input overrides, and reset one edit after a model change without freezing
unrelated defaults. Assert read-only inspection leaves session content and
modification state unchanged and makes no upstream model request.
Add a package script named `integration:tool-schema-control`:

```bash
npm --workspace @crystal-lattice/frontend-sdk run integration:tool-schema-control
```

**Stage exit:** the generic path is usable without new frontend grouping,
reuses the working helpers, preserves Stage 1 behavior, and has documented
configuration and inspection examples. This does not complete the historical
grouped-editor requirements.

### Implementation decisions and open questions

Approved direction:

- Flat instruction settings, explicit Sonnet defaults, configuration-owned
  model selection, shared pure helpers, and the existing system-message
  behavior.
- Two complete stages, with the working Claude update in Stage 1.
- Generic backend/configuration and inspection in Stage 2; grouped frontend
  controls remain outside this task.
- No new Claude tools package, request-values registry, metadata bridge, or
  publication hook.

Material choices to resolve before the affected implementation:

1. **Native parameter behavior and local limits.** Investigate full/ranged
   Read behavior, WebFetch continuation, and Grep matching output. Confirm
   exact supported semantics and any application-specific size limits.
   A previously suggested 1 MiB larger-read cap was a proposal, not observed
   upstream behavior or an approved requirement.
2. **Bash truncation and artifacts.** Recommend a bounded preview with an
   omission marker. Decide head/tail allocation, counting/marker policy,
   treatment of failure/cancellation results, and whether full output is
   persisted, including its ownership and lifetime. Preserve cwd/status
   extraction before truncation.
3. **Runtime syntax and evaluation.** Review `$runtime`, `$code`, and
   `$template` node shapes, helper namespaces, dependency/cycle handling,
   evaluation lifetime, existing-context availability, raw protection,
   escaping, and diagnostics. Do not silently choose fallback/error behavior
   for unspecified inputs. Configuration scripting is trusted code, like
   existing system-message scripting; do not claim a sandbox.
4. **Schema identity and edit paths.** Define qualified identities for
   duplicate names, stable paths for nested inputs/arrays, edits applicable to
   custom tools, and treatment of unknown/absent tools or fields.
5. **Explicit override/reset semantics.** Preserve untouched values and let
   reset reveal the current model default. Specify how permanent config and
   stored/request overrides interact without changing unrelated global merge
   behavior.
6. **Inspection representation and action.** Finalize the supported structured
   result, readable display, source/override attribution, and wire-preview
   boundary using existing public action facilities.

Keep unresolved recommendations outside implemented behavior. Seek approval
for public or persisted decisions not already authorized by an approved plan
or specification; update this task when a material choice changes the plan.

### Documentation

The user approved the need, ownership, scope, and smallest proposed file set
for these specifications as part of this handoff. Draft each within its owning
stage before the affected implementation; no additional placement approval is
needed if this scope remains unchanged.

| Stage | Specification | Owner and behavior |
|---|---|---|
| 1 | `plugins/claude-tools/docs/development/specifications/configurable-instructions.md` | Claude instruction settings, defaults, helpers, assets, and updated callable/output behavior. |
| 2 | `core/python/docs/development/specifications/configuration-runtime-values.md` | Configuration evaluation syntax, ordering, types, dependencies, literals, and diagnostics. |
| 2 | `plugins/tool-schema-control/docs/development/specification.md` | Generic schema policy, identities, editing, reset, and inspection. |

Start with one substantive page per specification and concise live requirement
states. Add separate pages only when they help readers. Use stable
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
- [ ] Stage 2: draft the two generic specifications and resolve their public
  syntax, identity, inspection, and override/reset decisions.
- [ ] Stage 2: deliver shared runtime evaluation and the Tool Schema Control
  backend, consuming the Stage 1 helpers through installed-package paths.
- [ ] Stage 2: complete decisive inspection/request integration, preserved
  system-message behavior, current documentation, and requirement evidence.
- [ ] Complete the task lifecycle notes after execution, retaining unresolved
  or deferred scope explicitly.

### Requirement verification

All evidence below is planned, not completed implementation evidence.

| Requirements | Decisive evidence |
|---|---|
| R1, R2 | Stage 1 public backend/production SDK integration observes outgoing model-selected prompts and schemas for Sonnet, Opus, Haiku, model changes, and a non-Claude consumer receiving explicit Sonnet defaults. Check relevant provider reasoning options survive composition. |
| R3 | Real tool consumers and Stage 1 request integration show flat template, guidance, and parameter-description overrides affecting the sent schema while execution flags retain their actual meaning. |
| R4 | Real filesystem/shell/search and HTTP-backed WebFetch behavior tests prove new arguments and pagination/cache behavior. Bash emits over-limit success/failure output and retains correct exit/cwd information. The Stage 1 integration invokes representative implemented tools through the normal tool loop. |
| R5 | Public config/evaluator tests prove typed values, selected branches, ordering, cycles, and literal boundaries. Real system-message and generic tool-policy consumers use the shared helpers; an evaluator-only test is insufficient. |
| R6 | Stage 2 public action/request integration proves effective inspection, configured gating, description/input edits, supported interop formats, and non-mutating inspection. Inspect actual policy results and production-converted requests. |
| R7 | Stage 2 integration distinguishes tool defaults, configured defaults, explicit literal/template overrides, model changes, and reset. Literal braces/code examples and inserted values are not unexpectedly reevaluated. |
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
pytest plugins/claude-tools/tests -q -m 'not integration'
pytest application/python/tests/test_claude_system_message_helpers.py -q
pytest application/python/tests/test_default_config_effective_agent_configs.py -q
pytest plugins/feature-system-message/tests -q
```

Stage 2 should add focused core runtime-value tests and the new plugin's package
tests. The following paths/scripts are planned additions, not existing checks:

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
