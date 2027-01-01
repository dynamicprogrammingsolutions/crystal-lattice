# feature-system-message

Feature plugin providing configurable system-message templating for request-time prompt composition.

## Overview

This plugin lets application config define a default system-message template plus named variables.
The template is rendered for each request without mutating the stored core session history.

Earlier features may also contribute request-scoped template variables by writing
`state["system_message_variables"] = {"NAME": "value"}` during
`initialize_request()`. Those values are merged just before template rendering and
override config-defined variables with the same name for that request only.

When using the application resolver, declare file sources and Python scripts
in trusted configuration. Stored and one-off overrides can supply ordinary
values. The application resolves explicit `$template` and `$code` values
before this feature performs its own variable substitution. See the
[runtime values guide](../../application/python/docs/configuration-placeholders.md#runtime-values).

Supported variable sources:

- string: direct replacement text
- `{"text": "..."}`: explicit inline text
- `{"files": ["path1.md", "path2.md"]}`: concatenated file contents
- `{"code": "path/to/helper.py"}`: execute a Python helper file
- `{"inline_code": "...python..."}`: evaluate or execute inline Python

Any object-form variable may also include:

- `{"condition": {"code": "path/to/check.py"}}`
- `{"condition": {"inline_code": "is_git_repo()"}}`
- `{"runtime_code": "path/to/variable_runtime.py"}`

When a condition is falsey, the variable resolves to an empty string and the main value is not read or executed.

Optionally, the `system_message` object may also include:

- `"runtime_code": "path/to/runtime.py"`

That file is executed once per request, and all exported non-underscore globals from it become the runtime namespace for `inline_code`, file-backed `code`, and their condition variants.

Individual variables may also define their own `runtime_code`. When present, that helper is loaded after the top-level runtime and augments the namespace for just that variable. This makes it possible to reuse focused helpers such as a shared `TASKS` toggle across multiple prompt templates without forcing every template to share the same top-level runtime file.

The runtime namespace always includes:

- `CONFIG`: the effective resolved config dict for the current request
- `RUN_CONTEXT`: current request `agent_id`, effective `model`, and safe
  `reasoning_settings`; empty during UI queries without an active request.

The feature runs at priority 1000, after ordinary request shaping such as
request-options (200). It preserves normalized shared config from earlier
initialization hooks. Features that shape model/reasoning values used in the
compiled message should run before it.

When the application asks the feature for UI schema, the runtime namespace also includes:

- `TAGS`: resolved capability tags for the effective config
- `MODELS`: resolved model descriptors for the effective config

If `runtime_code` exports a zero-argument `get_ui_elements()` function, the feature calls it and merges the returned list into the UI schema.

## Inspect the Effective Message

The feature contributes a **Show compiled system message** session action.
Run it from the active conversation's actions to compile the effective
developer/system message and display it in a dialog.

The dialog uses the same compilation path as an ordinary model request. It
therefore reflects:

- the effective session configuration;
- the selected system-message template and variables;
- conditional sections such as task guidance;
- current repository instructions loaded through configured helpers;
- providers that send a native system message or top-level instructions.

Inspection does not call the model, add a conversation message, or replace
provider-native history. The action is explicitly non-mutating, so it does not
save the session, change its modification time, or report it as updated. When
no effective message is configured, the dialog explains that there is no
compiled message to display.

Mobile presents the result in a bounded modal and desktop opens a separate
action-display window. Lengthy prompts scroll inside the display while the
title and Close control remain available.

In the default Crystal Lattice configuration, enable task guidance before
inspection when it should be included:

- terminal: `/set include_tasks true`;
- mobile: **Messages** → Settings gear → **Session settings** →
  **Include TASKS Guidance**;
- desktop: active chat → **Settings** → **Session settings** →
  **Include TASKS Guidance**.

The action is available through the ordinary session-action schema, so
frontends do not need provider-specific inspection logic.

## Literal request-scoped append

`system_message_append` adds literal text after the compiled base
system/developer instructions. It leaves template rendering intact and does
not expand placeholders in the appended text. An append supplied through
request overrides lasts for that request's tool loop; repeat it for a later
follow-up if required. The feature must be enabled.

Local callers can use `runtime.inspect_run(..., instructions_append=...)` and
`runtime.run(..., instructions_append=...)`. CLI callers use
`inspect`/`run --instructions-append-file PATH` or `--instructions-append TEXT`.
The inspection path performs ordinary initialization without inference or
session writes; complete instructions are explicitly available from the SDK
or CLI `inspect --instructions` / `--output PATH`.

## Example

```json
{
  "plugins": [
    "path:${env:BUILTIN_PLUGINS}/feature-system-message"
  ],
  "agents": {
    "gemini": {
      "provider": "openrouter_gemini_tools",
      "system_message": {
        "template": "${file:${env:CONFIG_DIR}/system_messages/gemini/template.md}",
        "runtime_code": "${env:CONFIG_DIR}/system_messages/helpers/runtime.py",
        "variables": {
          "PREAMBLE": {
            "files": [
              "${env:CONFIG_DIR}/system_messages/gemini/preamble.md"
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

## `inline_code`

`inline_code` supports two lightweight forms:

- Single expression: the result is used directly.
- Block execution: the plugin executes the code and reads `VALUE` from the resulting namespace.

Examples:

```json
{
  "WORKING_DIRECTORY_LINE": {
    "inline_code": "f'Current working directory: {cwd}'"
  }
}
```

```json
{
  "GIT_SECTION": {
    "inline_code": "if is_git_repo():\n    VALUE = '# Git Repository\\n\\n- Review changes with git status before committing.'\nelse:\n    VALUE = ''"
  }
}
```

If an inline block does not set `VALUE`, the rendered value becomes an empty string.

`inline_code` only sees builtins by default. If you want convenience names such as `cwd` or `is_git_repo()`, define them in `runtime_code`.

Because `CONFIG` is always present, inline snippets and helper files can also branch on ordinary config values such as `provider`, `model`, or custom keys.

## File-Backed `code`

The existing `code` behavior is preserved.

The plugin executes the referenced Python file with `runpy.run_path(...)` and then looks for:

- `SYSTEM_MESSAGE_VALUE`
- or a callable `get_value()`

If neither produces a value, the rendered result becomes an empty string.

Example helper file:

```python
import os
from pathlib import Path


def get_value() -> str:
    agents = Path(os.getcwd()) / "AGENTS.md"
    if not agents.is_file():
        return ""
    return "# Contextual Instructions\n\n" + agents.read_text(encoding="utf-8")
```

## `runtime_code`

Use `runtime_code` when you want a reusable, config-defined namespace for dynamic sections.

Example runtime file:

```python
import subprocess
from pathlib import Path


cwd = str(Path.cwd().resolve())


def git_root(path: str | None = None) -> str | None:
    target = Path(path or cwd)
    proc = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def is_git_repo(path: str | None = None) -> bool:
    return git_root(path) is not None
```

All exported non-underscore globals become available to dynamic code.

That means `inline_code` or `condition.inline_code` can use names such as:

- `CONFIG`: effective resolved config for the current request
- `cwd`: current working directory as an absolute string
- `is_git_repo(path: str | None = None) -> bool`
- `git_root(path: str | None = None) -> str | None`

but those names now come from your config-defined runtime file rather than from the feature plugin itself.

`runtime_code` may also contribute config UI. If it exports a zero-argument `get_ui_elements()` function, the feature evaluates that helper with `CONFIG`, `TAGS`, and `MODELS` already present in the runtime namespace.

Variable-level `runtime_code` helpers may also export `get_ui_elements()`. The feature merges UI entries from the top-level helper and any variable-level helpers, deduplicating exact duplicates.

## Recommended Pattern

- Keep large static instruction text in markdown files.
- Use `files` or `${file:...}` to load those files into the template.
- Put reusable imports, helpers, and convenience values in `runtime_code`.
- Use `condition` for whole-section inclusion.
- Use `inline_code` for short dynamic strings.
- Use `code` for moderately complex dynamic sections such as optional local-instructions blocks.
- When another feature needs request-scoped prompt sections, write
  `state["system_message_variables"]` and, if needed, pre-populate
  `state["request"]["messages"]`; this feature preserves existing request message
  overrides while rendering the final system message.

See
[application/python/agent_terminal_app/default_config/config.json](../../application/python/agent_terminal_app/default_config/config.json)
for a multi-vendor example that follows this pattern.

## Vendor system messages

The application's default system messages for Gemini, Qwen, Grok and Kimi
(`application/python/agent_terminal_app/system_messages/<vendor>/`) were
derived from those tools' own prompts. Their sources, the placeholders and
the rules for each are recorded in
[docs/development/vendor-system-messages.md](docs/development/vendor-system-messages.md).

## License

Copyright 2026 Dynamic Programming Solutions Kft.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

<http://www.apache.org/licenses/LICENSE-2.0>

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
