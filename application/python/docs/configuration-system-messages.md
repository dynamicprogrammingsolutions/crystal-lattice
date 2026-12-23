# System-message configuration

Multi-vendor configurations can keep large system messages readable by
combining Markdown files with `feature-system-message`.

## Recommended pattern

- Put large static sections in Markdown files.
- Load the template with `${file:...}`.
- Define reusable runtime helpers with `system_message.runtime_code`.
- Load static sections with `files`.
- Use `condition` for optional sections.
- Use `inline_code` for short runtime values.
- Use file-backed `code` helpers for moderately complex dynamic sections.

```json
{
  "plugins": [
    "path:${env:BUILTIN_PLUGINS}/openrouter",
    "path:${env:BUILTIN_PLUGINS}/feature-system-message"
  ],
  "agents": {
    "default": {
      "provider": "openrouter_gemini_tools",
      "system_message": {
        "template": "{{BASE}}\n\n{{GIT_SECTION}}\n\n{{WORKING_DIRECTORY_LINE}}",
        "runtime_code": "${env:CONFIG_DIR}/system_messages/helpers/runtime.py",
        "variables": {
          "BASE": {
            "files": [
              "${env:CONFIG_DIR}/system_messages/gemini/preamble.md",
              "${env:CONFIG_DIR}/system_messages/gemini/core-mandates.md"
            ]
          },
          "GIT_SECTION": {
            "files": [
              "${env:CONFIG_DIR}/system_messages/gemini/git-section.md"
            ],
            "condition": {
              "inline_code": "is_git_repo()"
            }
          },
          "WORKING_DIRECTORY_LINE": {
            "inline_code": "f'Current working directory: {cwd}'"
          }
        }
      }
    }
  }
}
```

## Inline and file-backed code

`inline_code` supports:

- expression form: the expression result is rendered;
- block form: the block sets `VALUE`.

`runtime_code` executes once per request and exports non-underscore globals to
the namespace used by `inline_code`, file-backed `code`, and their conditions.

The namespace always includes:

- `CONFIG`: effective resolved request config.

During request compilation it also includes `RUN_CONTEXT`, containing
`agent_id`, `model`, and `reasoning_settings` for the current request. The
system-message feature runs after ordinary request shaping and derives these
values from initialized provider input and effective configuration. UI-schema
queries have no active request and receive an empty `RUN_CONTEXT`.

During UI-schema queries it also includes:

- `TAGS`;
- `MODELS`.

If runtime code exports a zero-argument `get_ui_elements()` function, the
feature merges its returned items into the normal UI schema.

Typical runtime exports include:

- `cwd`;
- `is_git_repo()`;
- `git_root()`;
- `Path`;
- `os`.

Without `runtime_code`, snippets see Python builtins unless they import what
they need.

Configuration-owned runtime helpers can inspect `CONFIG`, including values
selected by mixins and variants.

## Claude instruction profiles

The shipped Claude profiles retain a stable outer template with one
`{{CLAUDE_INSTRUCTIONS}}` variable alongside environment, task, workspace and
access sections. `$variants` selects a complete model instruction file and
independent cwd and `cd` preference text. The generic
[runtime template](configuration-placeholders.md#runtime-values) resolves
these bindings before the system-message feature renders the outer template.
A model change updates the selected content in an existing session. User
system messages still take precedence.

Sonnet is the explicit baseline for non-Claude models as well. Include
`claude_system_message` for the prompt and `claude_tool_schemas` for the
model-specific Bash description. Each mixin keeps its `$variants` inside
the template they select. The tools supply all remaining fields. The
Anthropic provider applies `anthropic_model_variants` independently. Use
`tool_schema_defaults` for configured descriptions and `tool_schema_overrides`
for individual edits. Inspect the result with **Inspect tools**. Changing
text leaves execution settings such as `bash_cwd_persistence` intact.

Keep `runtime_code`, `code`, `inline_code`, file-backed variables and script
conditions in trusted configuration. Session and request overrides can supply
plain replacement text and ordinary input settings.

See [Claude tool instruction configuration](../../../plugins/claude-tools/README.md#instruction-configuration)
for template, parameter-description, output-limit, and pagination examples.

## Complete examples

- [Bundled default configuration](../agent_terminal_app/default_config/config.json)
- [feature-system-message](../../../plugins/feature-system-message/README.md)

## Optional Crystal Lattice access guidance

The bundled default config defines one shared `crystal_lattice_access` mixin.
Maintained vendor templates end with:

```text
{{CRYSTAL_LATTICE_ACCESS}}

{{CRYSTAL_LATTICE_CLI_ACCESS}}
```

The mixin contains both complete access values and a separate parent-only
`CRYSTAL_LATTICE_DELEGATION_GUIDANCE` value under `text`, followed by small
named variables that read only the corresponding runtime access values. The
full section uses `include_crystal_lattice_access()`; the CLI-only section uses
`include_crystal_lattice_cli_access()`. Those access conditions are mutually
exclusive. The delegation section accompanies either valid mode.

The helper contributes the `include_crystal_lattice_access` checkbox,
defaulting to false, validates availability, and formats current request
selection values for the config-owned examples. It contains no command, SDK,
history, documentation, or delegation instruction prose.

When full values are available, the UI and compiled message identify CLI and
Python SDK access. When only CLI values are available, the UI explicitly says
**CLI only** and only that section compiles. When CLI values are unavailable,
the element remains visible with `disabled: true` and a description naming
the problem.

The CLI invocation includes the active `--config` and `--sessions-dir`, which
is important when the agent is working in another project's directory.

The delegation section gives positive directions for preparing a child's
instructions and user assignment, explains that a new child does not receive
the current conversation, and renders current effective agent/model/reasoning
values. It identifies relevant requested operations and mandates reading the
appropriate documentation section for unfamiliar or insufficiently explained
behavior.

Use the local runtime's `instructions_append` argument or CLI
`--instructions-append-file` for literal request-scoped child customization.
These map to the feature's `system_message_append` setting while preserving
the configured base. They apply throughout one request/tool loop and must be
repeated on a later follow-up when needed. See the inspection/append examples
in the headless-run guide.

See [Local headless agent runs](headless-agent-runs.md#let-a-configured-agent-delegate-from-another-project)
for the rendered behavior, runtime-layout differences, and existing-config
adoption.