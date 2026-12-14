# Tool Schema Control

Status: **Implemented**

One generic feature plugin provides configured tool availability,
description/input-description overrides, and read-only effective-schema
inspection. Package: `tool-schema-control`; plugin ID: `tool_schema_control`.
Execution behavior and callable schemas remain owned by the tools.

## Configuration and precedence

```json
{
  "tool_schema_defaults": {
    "ExampleTool": {
      "description": "Search an index.",
      "parameter_descriptions": {
        "query": "The text to search for."
      }
    }
  },
  "tool_schema_overrides": {
    "ExampleTool": {
      "parameter_descriptions": {
        "query": "An exact phrase to search for."
      }
    }
  }
}
```

The effective description is `"Search an index."` and the effective `query`
description is `"An exact phrase to search for."`.

Values use the
[runtime-value contract](../../../../core/python/docs/development/specifications/configuration-runtime-values.md).
Trusted configuration can author templates, file inputs and parameter
descriptions directly in either map. The name `tool_schema_overrides`
describes the policy layer. It does not grant permission to execute JSON
submitted as session or request data. The plugin receives resolved values
and never interprets those inputs as code. A tool needs no custom description
settings for generic editing.

For example, a description can explicitly request rendering:

```json
{
  "tool_schema_defaults": {
    "ExampleTool": {
      "description": {
        "$template": "Search the {{INDEX}} index.",
        "variables": {
          "INDEX": "catalog"
        }
      }
    }
  }
}
```

The description resolves to `"Search the catalog index."`. Bindings can also
use computed values under the runtime-value contract. Helper selection and
domain-specific binding logic are supplied by configuration; this plugin
does not interpret helper names or individual placeholders. Concrete consumer
configuration belongs in the delivery task.

Apply these layers:

1. The schema actually contributed by the tool (possibly already configured).
2. `tool_schema_defaults`, including current model-selected composition.
3. `tool_schema_overrides`, representing explicit edits.
4. Final availability policy and production provider serialization.

These are field-level policy layers over schemas. They do not change unrelated
application configuration merge semantics.

A plain description string is final text. A `$template` value explicitly asks
for rendering. Do not rerun a plain replacement through a tool's compiler.
Names, parameter types, required sets, grammar definitions, and execution are
not editable through description settings.

## Identity and fields

An unqualified policy key such as `ExampleTool` selects that semantic tool name
when unambiguous. Use an explicit selector for a qualified target.

```json
{
  "tool_schema_overrides": {
    "selected-example": {
      "selector": {
        "plugin_name": "example_tools",
        "tool_name": "ExampleTool"
      },
      "enabled": false
    }
  }
}
```

The map key is the policy entry's label when `selector` is present. Inspection
returns contributing identity separately; it never invents a plugin identity
for provider-only schemas. Provider-shaped tools can be selected by their
unambiguous semantic name in that request.

Policy fields are `selector`, `enabled`, `description`, and
`parameter_descriptions`. Description values resolve to strings; `enabled`
resolves to a boolean. `parameter_descriptions` resolves to a mapping of
existing input paths to strings. Individual descriptions may use explicit
templates or computations under the runtime-value contract, with validation
of their resolved values.

For parameter descriptions, a simple key selects a top-level property
literally. A key beginning with `/` is a JSON Pointer relative to the input
schema, such as `/properties/files/items/properties/path`. Slash/tilde escaping
allows literal special characters in field names. Editing always targets an
existing schema node; it never creates inputs.

Inactive/unavailable tool entries remain configured and are reported as
inactive, allowing shared agent configurations. Ambiguous active selectors,
unknown active input paths, and edits unsupported by a schema format produce
actionable policy diagnostics; they are not silently applied to another tool.

## Stored edits and reset

Model/configuration defaults remain separate from explicit edits. Stored edits
must not contain copies of model-rendered default schemas.

The override map remains one ordinary object-valued setting under the
application's existing whole-object replacement contract. A client making a
field edit reads the stored explicit map, changes that field, and writes the
map back, retaining other stored entries. It does not merge an effective
rendered schema into that map.

Removing one description edit exposes the current corresponding default.
Deleting the last stored entry deletes the setting override and restores the
configured base value. Model changes reevaluate selected templates in trusted
configuration. Plain session description strings stay explicit.

There is no implicit deep merge of separate authored/session/request override
objects. Permanent model-sensitive policies belong in `tool_schema_defaults`.
The precedence/replacement implications must be documented for callers before
the future grouped editor implements per-field controls.

## Integration boundary

Use the existing `prepare_tools` path for contributed tool descriptors and
immutable format-aware editing. Refresh description metadata after edits,
rather than displaying the descriptor's cached old description.

Provider extensions may add server/built-in tools after that catalog is formed.
Inspection must include those actual definitions as well. Use the existing
request preparation/payload boundary to apply the final policy and inspect
provider-shaped schemas; account for supported provider overrides such as
`extra_body.tools`. A wire preview uses production serialization rather than
assuming the early catalog is the exact body.

Native Anthropic tools, OpenAI chat function tools, Responses function/custom
tools, and provider-managed built-ins have different editability. Built-ins
without caller-editable descriptions/inputs remain inspectable and gated where
the provider protocol permits; do not add illegal JSON fields.

`enabled: true` cannot load plugins or reintroduce a tool removed by another
availability policy. `disable_all_tools` remains authoritative. Following the
existing tool-gating contract, advertised availability is not a new execution
authorization boundary.

Detect a named `tool_choice` that targets a disabled tool and report a
configuration conflict. Do not silently force another named tool. If the final
tool list is empty, do not emit a contradictory tools/tool-choice payload.

## Inspection

The `inspect_tools` action declares `mutates_session: false`. Use existing
action/display facilities, returning structured `data` plus a readable display.
The action makes no model request, does not execute user tool calls, and does
not save or modify the session. Normal discovery/preparation may be needed.

For each available or policy-gated tool, report:

- contributing identity, semantic name, and schema format;
- tool-contributed and effective schema/description;
- inputs with stable paths and accurate editability;
- configured-default and explicit-override attribution;
- final advertised availability and policy diagnostics;
- a clearly labeled provider-converted view when available.

The plugin advertises `tools --session ID`, `/tools` and **Inspect tools**
through the [command and action UI contract](../../../docs/ui-elements.md#command-elements-cli_command-and-slash_command).
Each binds `inspect_tools` to the selected session. The standalone command
uses the saved session, returns the display body by default and emits the
structured `data` value with `--format json`. The terminal can also inspect
an unsaved session in memory. All surfaces use the same request preparation.

The text modal renders YAML from the filtered provider schemas. Each
advertised entry contains its semantic name, optional plugin, provider
format and nested schema. Separate compact lists identify unavailable tools
and inactive settings. Full attribution and contributed definitions remain in
the structured result. The display never serializes the underlying request.

Unknown/opaque formats remain inspectable with honest read-only limitations.
Invalid policy must be shown as invalid, not as a fabricated successful wire
preview. Do not expose complete configuration, credentials, or internal state
while attributing a tool field's source.

The grouped editor and generic frontend grouping contract are separate work.
Do not create a large flat settings form or a new frontend component type for
this headless delivery.

## Verification and state

| ID | Outcome | Implementation | Verification | Documentation |
|---|---|---|---|---|
| TSC-001 | Defaults, explicit overrides, availability, and supported format edits | Implemented | Automated | Documented |
| TSC-002 | Correct model changes, stored edits, and reset | Implemented | Automated | Documented |
| TSC-003 | Non-mutating inspection matches actual outgoing definitions | Implemented | Automated | Documented |
| TSC-004 | Shared runtime/helper consumers and literal boundaries | Implemented | Automated | Documented |

The decisive integration crosses public backend APIs, the production frontend
SDK, real feature/interop code, and recording provider endpoints. Verify
contributed and provider-injected tools, literal/template edits, input edits,
gating, reset after a model change, and the absence of a model request or
session mutation during inspection.

`tests/test_policy.py` covers schema formats, qualification, nested inputs,
opaque tools and conflicting choices. The SDK's
`backend.tool-schema-control.integration.test.ts` compares prepared definitions
with recorded Anthropic and OpenRouter requests. Inspection omits private
provider options. See the [plugin guide](../../README.md) for configuration
and reset behavior.
