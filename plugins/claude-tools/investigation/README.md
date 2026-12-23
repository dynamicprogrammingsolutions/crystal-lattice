# Claude Tools Investigation

This directory contains AI-assisted, behavior-driven investigation assets for
matching Claude Code's publicly visible standard-tool behavior.

Raw logs are written to `raw/` and ignored by git. Generated,
implementation-relevant fixtures are normalized to remove credentials,
user-home paths, volatile IDs, temporary paths, and other run-specific data
before they are committed under `fixtures/`. Human-readable implementation
directions live under `notes/`.

The normalized fixtures, investigation scripts, and notes are Crystal Lattice
project materials licensed under Apache-2.0. They are not raw Claude Code logs.
See the package [provenance statement](../PROVENANCE.md) for the full
compatibility and non-affiliation boundary.

## Local fake-endpoint capture

Use this method to inspect the actual system instructions, model selection,
request settings, and tool schemas assembled by the installed Claude Code
binary. It needs Python and Claude Code, with no Ollama, sibling proxy, account,
or paid inference:

```bash
python plugins/claude-tools/investigation/scripts/capture_claude_requests.py
```

The default matrix captures the eight explicitly selected standard tools for
the three Claude 5.5 models, three older model IDs, the `opus`/`sonnet`/`haiku`
aliases, and one non-Claude model control.

To compare tool availability and prompt construction, capture additional
profiles:

```bash
python plugins/claude-tools/investigation/scripts/capture_claude_requests.py \
  --models claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5 \
  --profiles none default eager
```

Profiles:

- `none`: `--tools ""`;
- `standard`: `Read,Write,Edit,Bash,Glob,Grep,WebFetch,WebSearch`;
- `default`: the CLI's default inventory, including deferred tool loading;
- `eager`: the default inventory with `ENABLE_TOOL_SEARCH=false`, exposing
  schemas that would otherwise be deferred.

The script starts a loopback-only fake Anthropic Messages API and returns a
fixed text response. Claude Code still constructs its own requests. The fake
response does not invoke tools or measure their runtime behavior.

Each invocation uses an isolated temporary workspace and `CLAUDE_CONFIG_DIR`,
project-only settings, an empty strict MCP configuration, fake credentials, and
disabled telemetry and auto-updates. Personal provider credentials and Claude
feature flags are not inherited. Auxiliary models are pinned except when
measuring the unmodified `haiku` alias.

Generated captures are stored under
`fixtures/cli-requests/<version>/<profile>/`:

- `<model>.json`: normalized system blocks, initial messages, tool schemas,
  selected request headers/options, and CLI completion evidence;
- `<model>.system.md`: readable top-level instructions, excluding the billing
  block;
- `<model>.context.md`: readable initial messages, including system-role turns
  and reminders.

The recorder excludes authentication headers and request metadata identifiers.
It normalizes user-home paths, temporary paths, encoded workspace keys, UUIDs,
and billing hashes. It fails instead of saving a capture containing an
unnormalized user-home path or its fake credentials.

Use `--claude` for a retained older binary, or `--output-root` to select another
capture destination. For a version comparison:

```bash
python plugins/claude-tools/investigation/scripts/capture_claude_requests.py \
  --compare \
    plugins/claude-tools/investigation/fixtures/cli-requests/2.1.154 \
    plugins/claude-tools/investigation/fixtures/cli-requests/2.1.346 \
  --report-dir \
    plugins/claude-tools/investigation/fixtures/cli-requests/comparison-2.1.154-to-2.1.346
```

The comparison produces `summary.json` and per-case system, context, and tool
diffs. A tool missing from the initial request is not necessarily removed:
check the captured deferred tool names and the `eager` profile.

See [the December 2026 findings](notes/cli-refresh-2026-12-11.md) for the recorded
38-capture comparison and its limits.

## Forwarding harness setup

The original tool-behavior harness assumes:

- Claude Code is installed locally and available as `claude`
- Ollama is running on `http://localhost:11434`
- the sibling proxy repo exists at `../openai-proxy`

Known-good proxy startup:

```bash
cd ../openai-proxy
node proxy.js http://localhost:11434/v1 9018
```

Known-good Claude environment shape:

```bash
ANTHROPIC_BASE_URL=http://localhost:9018/api
ANTHROPIC_API_KEY=ollama
ANTHROPIC_AUTH_TOKEN=ollama
ANTHROPIC_SMALL_FAST_MODEL=qwen3-coder-next:cloud
ANTHROPIC_DEFAULT_HAIKU_MODEL=qwen3-coder-next:cloud
```

The Qwen cloud model in that historical example is now retired. For a local
transport/capture check, the installed `qwen3.5:0.8b` model completes through
this proxy. Its response quality is not evidence of tool-behavior parity. Use
a capable available model for behavior investigations.

## Important Caveats

- Use `--setting-sources project` plus explicit `--settings` in scripts so user-level `~/.claude/settings.json` does not override the investigation environment.
- Use `--tools <ToolName>` to restrict the tool schemas sent to the model. `--allowedTools` is not sufficient for schema isolation.
- `--output-format stream-json` requires `--verbose` in Claude Code `2.1.126`.
- Pin both `ANTHROPIC_SMALL_FAST_MODEL` and `ANTHROPIC_DEFAULT_HAIKU_MODEL`. Claude otherwise emits auxiliary requests using a default Haiku model that Ollama usually does not provide.
- Claude Code may still attempt first-party bootstrap or telemetry calls and log 401s. Those do not necessarily mean the proxied tool investigation failed.
- The normalization scripts intentionally replace volatile ids, temp paths, and other run-specific data so the committed fixtures stay stable.
- Never commit raw logs, authentication material, local settings, or real
  user-home paths. Add normalization coverage before retaining a new kind of
  captured path or identifier.

Run the first investigation script with:

```bash
python plugins/claude-tools/investigation/scripts/investigate_read_tool.py --case success-small-file
```

Run the web investigations with:

```bash
python plugins/claude-tools/investigation/scripts/investigate_web_fetch_tool.py --case all
python plugins/claude-tools/investigation/scripts/investigate_web_search_tool.py --case all
```

Run the system-message investigation with:

```bash
python plugins/claude-tools/investigation/scripts/investigate_system_message.py \
  --case standard-tools --model qwen3.5:0.8b \
  --output-dir artifacts/claude-proxy-system-message
```

`--output-dir` lets a reproduction avoid overwriting the maintained historical
fixtures. Main-request selection uses the largest system payload because an
auxiliary title-generation prompt can also exceed 1,000 characters.
The system-message script also isolates `CLAUDE_CONFIG_DIR` so personal memory
does not enter these captures.
