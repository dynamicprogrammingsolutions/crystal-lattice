# Terminal guide

The Crystal Lattice terminal provides an interactive prompt over the same
sessions, requests, events, and configuration used by the HTTP application.

Start it with:

```bash
crystal-lattice --console
```

Run the terminal and HTTP server together with:

```bash
crystal-lattice --console --server
```

## Startup guidance and help

The maintained default configuration prints a concise quick-help summary when
the terminal starts. Configure `application.terminal_startup_help` as:

- `summary`: show the quick-help summary;
- `hint`: show one line pointing to `/help`;
- `off`: show only `Session started.`.

Use `/help` for the complete registered slash-command and keyboard-shortcut
catalog. The catalog is generated from the command registry, so plugin and
terminal command descriptions remain aligned with completion.

For noninteractive scripts, use the standalone `agents`, `run`, and `history`
commands instead of `--no-tty`. They return direct final results, support
persisted follow-ups, and keep machine output separate from progress. See
[Local headless agent runs](headless-agent-runs.md).

Use `/help config` to inspect application-level terminal settings and
plugin-contributed session settings. It shows schema defaults and current
application values; it does not imply that runtime-only command state is
persisted.

## Important commands

| Command | Purpose |
|---|---|
| `/help` | List registered commands and shortcuts |
| `/help config` | Show configurable session and application settings |
| `/new` | Start a new session |
| `/session` | List or select a session |
| `/agent` | Select the active agent |
| `/send` | Send a request using the current history |
| `/append` | Append a message without starting a request |
| `/cancel` | Hard-cancel the active request immediately |
| `/soft-cancel` | Stop after the active tool finishes |
| `/list` | Print message history or one message in full |
| `/modify` | Load a message into the prompt for editing |
| `/delete` | Delete a message or range |
| `/fork` | Fork the session at a message index |
| `/plugins` | Inspect or change per-session plugin enablement |
| `/set` | Set a session configuration override |
| `/action` | List or run applicable action-backed UI elements |
| `/tool-output` | Show or select live tool-output presentation |
| `/exit`, `/quit` | Exit the terminal |

Argument completion is available for commands that expose known modes,
sessions, agents, plugins, or configuration choices.

Run `/tools` to see the active session's advertised schemas, including
provider-added tools, in YAML-style text. This requires Tool Schema Control.
It works before the first message and leaves an unsaved session unsaved.
The [standalone command](headless-agent-runs.md#inspect-a-sessions-tools)
can also return JSON for a saved session.

Application plugins, features and provider extensions can contribute slash
commands. They appear in
`/help` and completion only when their `slash_command` UI element is applicable
to the active session. Top-level `cli_command` elements use independent token
paths, so one action may be exposed as both `crystal-lattice auth login codex`
and `/login codex`. Legacy `get_commands()` contributions remain top-level
only.

The Codex login command is one foreground operation:

```bash
crystal-lattice auth login codex --method browser
crystal-lattice auth login codex --method device-code
```

```text
/login codex method=browser
/login codex method=device-code
/logout
```

Browser login is for a browser on the same host as the terminal/backend. It
always prints the authorization URL, may open it best-effort in a local
interactive terminal, and supports `--no-open`. The plugin owns the localhost
callback listener and closes it after success, failure, cancellation, or
expiry. Device code is the remote/headless fallback. Neither flow requires
separate status commands; Ctrl-C cancels the active attempt.

The optional Anthropic auth plugin contributes:

```bash
crystal-lattice auth login anthropic --method browser
crystal-lattice auth login anthropic --method manual --no-open
```

```text
/login anthropic method=browser
/login anthropic method=manual
/logout
```

Browser mode is a same-host flow using the plugin-owned localhost listener.
Manual mode keeps the same command active and prompts privately for a
state-bearing callback URL, `code#state`, or query string. The secret
continuation is never a command argument. Saved OAuth credentials are consumed
by the direct Anthropic provider in `oauth` or applicable `auto` mode.
`/logout` invokes the applicable provider's existing logout action for the
active session. Login form arguments complete their names and declared select
values, including `method=browser`, `method=device-code`, and
`method=manual` where applicable.

## Running action UI elements

`/action` exposes applicable action-oriented UI elements, not every procedure
returned by a plugin:

```text
/action
/action [--scope application|session|session-list] [--plugin PLUGIN] ELEMENT_ID [NAME=VALUE ...]
/action --message INDEX
/action --message INDEX [--plugin PLUGIN] ELEMENT_ID [NAME=VALUE ...]
/action --ref REFERENCE
```

The unqualified element id is accepted when unique. Listings print the exact
qualified invocation for enabled entries and retain disabled entries with
their reason. Application, session, active-session-list, and message elements
receive their corresponding context. `--message` uses the same zero-based,
negative-index-normalizing behavior as `/list`.

Form inputs follow plugin declaration order. Inline `name=value` text is a
prefill and takes precedence over context `prefill_from`, which takes
precedence over a default. Unknown fields fail before prompting. Enter accepts
a displayed initial value; Enter skips an optional unset field; `:skip`
explicitly skips an optional default/prefill; `submit_empty` submits an empty
string. Required fields reprompt after invalid or empty input. Confirm
cancellation, Escape, or Ctrl-C returns without action invocation.

Integer, number, boolean, select/dropdown, multiline, secret, and password
inputs use type-appropriate prompts. Secret/password values cannot be supplied
inline, are never prefilled, and are not printed in help, command echoes, or
ordinary diagnostics.

Action displays and notifications register valid `run_action` follow-ups and
print an exact reference such as `/action --ref result-1`. A direct reference
retains its source form/dialog context until its display is superseded,
removed by non-preserving execution, invalidated by application replacement,
or the terminal exits. Notification references are reread from authoritative
notification state before execution.

An `invoke_ui_element` browser-login follow-up is reported as unavailable in
the terminal and is never converted into a bare provider start action. Use the
provider's complete `/login` command flow instead; it owns its terminal
listener and foreground lifecycle.

## Automatic notifications

Pending application notifications and pending notifications for the active
session render automatically. The terminal hydrates authoritative state at
startup, application replacement, event reconnect/cursor recovery, and session
switch. Identical revisions render once; newer revisions supersede older
content and follow-ups. Notifications for inactive sessions are ignored.

There is no notification-list or manual-refresh command. The terminal does not
aggregate other sessions, change focus, set badges, play sounds, or implement
a notification center.

## Requests and progress

Typing ordinary text starts a request. `/append` is the explicit way to add
text without requesting a model response.

The bottom toolbar shows the most specific active phase:

```text
Running: request
Running: LLM
Running: tool read_file
```

The request phase is the fallback between model and tool phases. Progress is
static rather than animated, and prompt redraw does not add progress frames to
scrollback. Permanent assistant and tool output continues to appear above the
prompt.

If terminal rewriting is unavailable, ordinary lifecycle lines and permanent
output remain readable. Headless `--no-tty` mode runs the prompt path with
dummy terminal output and does not provide a human-visible toolbar.

Use `/cancel` or `Ctrl-X C` to cancel the active request. Completion,
cancellation, errors, session changes, and shutdown clear transient progress
and tool-rendering state.

## Message headers and indices

Every semantic message header is separated from previous output by an empty
line and shows its session index when the event has one:

```text

[173] User:
Please inspect the repository.

[174] Assistant:
I’ll inspect the relevant files.

[175] Tool: shell
    rg --files
```

This applies to User, System, Assistant, and Tool headers in live output and
`/list`. Request, session, error, progress, footer, citation, and source lines
are not message headers and do not receive this separator rule.

For a streaming assistant response, the displayed index is reserved when the
LLM phase starts and matches the final event's `start_index`. If the request is
cancelled after partial output, no final assistant message may be stored at
that reserved index.

## Tool-output modes

Show the current mode:

```text
/tool-output
```

Select compact results:

```text
/tool-output one-line
```

Select full streaming output:

```text
/tool-output full
```

Full mode is the default. It streams tool content and prints the final
metadata footer.

One-line mode suppresses permanent streamed tool chunks while a call is
running; the toolbar still reports the active tool. When the call completes,
the terminal prints a compact two-line block:

```text
[7] Tool: read_file
    Read: README.md
```

The first line contains the stored message index and technical tool name. The
second line uses the tool-provided `display.single_line` preview when
available. Otherwise the terminal selects display-aware result content,
collapses whitespace, and applies the configured short character limit.

Use the displayed index to print the complete stored result:

```text
/list 7
```

Changing `/tool-output` affects the current terminal process. It does not
rewrite the application configuration or persist a per-session override.

## Inspecting agent instructions

Task guidance is a per-session setting. Enable it before working with tracked
tasks:

```text
/set include_tasks true
```

The mobile and desktop frontends expose the same task toggle through the
active conversation's **Session settings**. They also expose a **Show compiled
system message** session action that displays the effective message without
sending a model request or changing the session. The interactive terminal
exposes that action, when applicable, through `/action`.

## Listing and editing messages

Useful forms include:

```text
/list
/list 7
/list 3:8
/list short
/modify 7
/delete 7
/fork 7
```

`/list <index>` prints one message in full, including tool footer metadata.
`/list short` uses compact history presentation independently of the live
tool-output mode.

## Sessions, filters, and plugins

Session selection supports exact ids, search text, and command-local filter
overrides:

```text
/session
/session <session-id>
/session project search
/session --filter pinned_state=true
/session --filter session_status=todo,blocked
/session --filter pinned_state=any --filter session_status=any
```

`any` deactivates Boolean/select filters for that command. Multiple select
values use comma-separated values.

Plugin controls are stored in the session:

```text
/plugins
/plugins on <id-or-index>
/plugins off <id-or-index>
/plugins reset
```

## Application reload and provider keys

The built-in application-configuration plugin can request a full
`AgentApplication` replacement while the CLI process, HTTP listener, bridge,
and Bonjour integration remain alive. The runtime stops admitting new
application work, lets admitted requests and started tools finish, constructs
the replacement from current configuration and environment files, swaps it
in, closes the previous runtime, and resumes admission.

Application notifications report whether the reload was requested, completed,
or failed. New requests receive an application-reload-pending response while
the runtime drains.

Provider-key editing is configured under
`application.application_config`:

```json
{
  "env_file": "${env:CONFIG_DIR}/.env",
  "editable_env_keys": ["OPENROUTER_API_KEY"],
  "provider_env_keys": {
    "openrouter": "OPENROUTER_API_KEY"
  }
}
```

Only keys listed in `editable_env_keys` and mapped through
`provider_env_keys` can be changed. A key supplied directly by the process
environment is externally managed and is not overwritten through dotenv
editing.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl-N` | Start a new session |
| `Ctrl-Q` | Exit |
| `Ctrl-X S` | Send |
| `Ctrl-X A` | Append without sending |
| `Ctrl-X C` | Cancel the active request |
| `Ctrl-J` | Insert a newline |
| `Alt-Enter` | Insert a newline |

## Terminal configuration

These keys belong under the top-level `application` object:

| Key | Bundled default | Meaning |
|---|---:|---|
| `tool_output_line_limit` | `20` | Maximum displayed lines per full tool call; values at or below zero disable this limit |
| `tool_output_char_limit` | `2000` | Maximum displayed characters per full tool call; values at or below zero disable this limit |
| `tool_output_short_char_limit` | `200` when omitted | Maximum characters in a compact tool preview |
| `tool_output_short_one_line` | `true` | Collapse short/history tool content to one physical result line |
| `tool_output_short_line_limit` | `20` when omitted | Short-view line limit when one-line short output is disabled |
| `tool_output_live_one_line` | `false` | Initial `/tool-output` mode: `true` selects `one-line`, `false` selects `full` |
| `terminal_startup_help` | `"summary"` | Startup guidance: `summary`, `hint`, or `off` |

For line and character limits, a positive value enables that individual
limit. Setting both corresponding limits to zero or below leaves the content
unlimited.

Example:

```json
{
  "application": {
    "tool_output_line_limit": 20,
    "tool_output_char_limit": 2000,
    "tool_output_short_char_limit": 200,
    "tool_output_short_one_line": true,
    "tool_output_short_line_limit": 20,
    "tool_output_live_one_line": false,
    "terminal_startup_help": "summary"
  }
}
```

## Non-interactive console mode

For CI, subprocess tests, or a container without a TTY:

```bash
crystal-lattice --console --no-tty
```

This runs the console/session/event-polling path with `prompt_toolkit` pipe
input and dummy output. SIGTERM sends EOF and shuts the prompt down cleanly.