# Anthropic-Compatible Provider

Direct Anthropic API and Anthropic-compatible Messages provider for the AI
Agent Platform.

The package currently provides:

- ordinary and streaming Messages requests through the Anthropic Python SDK;
- API-key and saved Anthropic subscription OAuth consumption;
- model discovery;
- discovered-model dropdowns, manual model IDs, and compact composer model
  selection through one searchable, validated configuration UI contract;
- complete provider-native content-block history;
- request cancellation;
- tool schemas, calls, and results through `AnthropicToolsExtension`;
- thinking, redacted thinking, signatures, and native-history reconstruction
  through `AnthropicReasoningExtension`;
- official capability-driven reasoning settings and UI through
  `AnthropicReasoningControlsExtension`, including a model-dependent compact
  composer effort selector;
- raw request-body overrides through `RequestOptionsFeature`;
- compiled request-only messages and system instructions from
  `feature-system-message`, including literal request-scoped instruction append;
- standard and beta Anthropic SDK requests with configurable beta features
  and beta headers;
- formatted per-message, turn, and session usage through
  `AnthropicUsageExtension`;
- automatic 5-minute or 1-hour prompt caching through
  `AnthropicPromptCachingExtension`;
- automatic provider-native compaction through
  `AnthropicCompactionExtension`;
- independent thinking-retention and tool-use context editing through
  `AnthropicContextEditingExtension`;
- opt-in Anthropic server web search and web fetch through separate
  capability-gated extensions, with bounded citations/sources/activity
  metadata and reusable provider-native history;
- local Ollama compatibility for discovery, text, streaming, tools, thinking,
  usage, duration/TPS, and reasoning-effort passthrough.

Image attachments, cost estimation, and advanced server tools are not part of
the current implementation. OAuth acquisition and persistence live in the
separate `anthropic-auth-app` package.

## Installation

From the repository root:

```bash
python -m pip install -e core/python
python -m pip install -e "plugins/anthropic-compatible[dev]"
```

Install `application/python` as well when using the terminal or HTTP app.

## Official Anthropic configuration

Store the key in the repository-root `.env`:

```text
ANTHROPIC_API_KEY=...
```

Example application configuration:

```json
{
  "plugin_cache_dir": "~/.crystal/cache/plugins",
  "plugins": [
    "path:/absolute/path/to/plugins/anthropic-compatible"
  ],
  "providers": {
    "anthropic_api": {
      "provider": "anthropic",
      "api_key": "${env:ANTHROPIC_API_KEY}",
      "base_url": "https://api.anthropic.com",
      "model": "<discovered model id>",
      "capabilities": {
        "anthropic_reasoning_controls": true,
        "prompt_caching": true,
        "anthropic_server_web_search": true,
        "anthropic_server_web_fetch": true
      },
      "timeout": 300,
      "max_tokens": 4096
    }
  },
  "agents": {
    "default": {
      "provider": "anthropic_api"
    }
  }
}
```

Resolved `api_key` configuration is authoritative. Direct
`ANTHROPIC_API_KEY` lookup is a fallback for direct Core use.

## Anthropic subscription OAuth configuration

Load both packages:

```json
{
  "plugins": [
    "path:/absolute/path/to/plugins/anthropic-compatible",
    "path:/absolute/path/to/plugins/anthropic-auth-app"
  ]
}
```

OAuth-only provider:

```json
{
  "provider": "anthropic",
  "auth_mode": "oauth",
  "base_url": "https://api.anthropic.com",
  "anthropic_oauth_credentials_path": "${env:CONFIG_DIR}/auth/anthropic-oauth.json",
  "model": "<discovered model id>"
}
```

`auto` prefers a saved OAuth credential on the official Anthropic host and
uses the existing API-key path only when no OAuth credential exists. Once
OAuth owns a request, refresh or request failure does not fall through to an
API key, compatible endpoint, or OpenRouter.

OAuth is rejected for nonofficial base URLs. The auth feature preflight
refreshes expiring credentials under the shared credential lock. The provider
uses bearer auth, the Claude Code `x-app` header and system block, the two
required OAuth betas, and known-tool canonicalization only in effective OAuth
mode. The user-agent is configured separately and has no default. One HTTP 401
may refresh and retry before any output event; no post-output auth retry occurs.

The saved token and refresh adapter remain private runtime state. They are not
copied into provider config, session/native history, logs, or diagnostics.
Hosted subscription acceptance remains separately gated.

## Ollama configuration

Start Ollama and install a model with the required capabilities:

```bash
ollama pull qwen3.5:0.8b
```

Example:

```json
{
  "plugins": [
    "path:/absolute/path/to/plugins/anthropic-compatible"
  ],
  "providers": {
    "anthropic_local": {
      "provider": "anthropic",
      "api_key": "ollama",
      "base_url": "http://localhost:11434",
      "model": "qwen3.5:0.8b",
      "timeout": 60,
      "max_tokens": 512
    }
  },
  "agents": {
    "default": {
      "provider": "anthropic_local"
    }
  }
}
```

Compatible endpoints may omit official capabilities or reject fields that the
official API accepts. The current local contract covers text, streaming,
tools, thinking, and usage.

Raw reasoning effort values use `request_options.output_config.effort`.
Ollama validates and interprets the selected model's supported levels. Do not
also set `thinking.type` when testing graded effort because Ollama gives the
explicit boolean thinking mode precedence.

## Provider configuration

Provider-owned keys:

- `provider`: `anthropic`;
- `auth_mode`: `api`, `oauth`, or `auto`;
- `provider_transport`: `sdk` by default, or `requests` for fixed runtimes
  without the Anthropic SDK dependency closure;
- `api_key`: resolved API key;
- `anthropic_oauth_credentials_path`: optional path to the versioned OAuth
  credential file; defaults to `${CONFIG_DIR}/auth/anthropic-oauth.json`;
- `base_url`: API root, default `https://api.anthropic.com`;
- `model`: selected model ID;
- `anthropic_version`: API version header, default `2023-06-01`;
- `timeout`: request timeout seconds, default `300`;
- `max_retries`: SDK pre-output retry count, default `2`;
- `max_tokens`: maximum generated tokens, default `4096`;
- `headers`: additional non-secret headers;
- `user_agent`: optional `User-Agent` header, with no default;
- `betas`: beta identifiers passed through the SDK beta Messages API;
- `beta_headers`: beta identifiers composed into the Anthropic beta header.

The requests transport supports model discovery, standard and beta Messages
requests, streaming events, tools, reasoning blocks, usage, and cancellation.
The official SDK remains the default for ordinary installations.

The provider owns transport, native Messages history, cancellation, model
discovery, and redacted request failures. It remains usable for plain text when
all provider extensions are disabled.

### User-agent configuration

Set `user_agent` on the provider to send a specific client identity:

```json
{
  "providers": {
    "anthropic": {
      "provider": "anthropic",
      "user_agent": "claude-cli/2.1.280"
    }
  }
}
```

The value is sent for model discovery and ordinary and streaming Messages
requests, in API-key and OAuth modes, through both transports. No Claude Code
version is selected automatically. Choose a value compatible with the models
you use.

An explicit `User-Agent` in `headers` is also supported, regardless of header
name casing. `user_agent` takes precedence when both are configured. If neither
is configured, no `User-Agent` header is sent, including transport-generated
defaults. Setting `user_agent` to an empty string also omits the header.

The shipped terminal/HTTP and embedded iOS configurations explicitly set
`claude-cli/2.1.280`. This is a configuration value, not a provider fallback.
Hosted subscription OAuth tests confirm that Opus 5.5 accepts this value and
an omitted header through both transports. Advertising `claude-cli/2.1.251`
instead returns HTTP 400 with `claude_code_version_too_old`.

## Server web tools

Official configurations can advertise optional server web search/fetch
capabilities while leaving both tools disabled by default. The extensions use
the supported basic direct-call descriptors, expose only upstream-supported
controls, map bounded server activity/citations/sources into public metadata,
and retain complete native result blocks for follow-up turns.

These tools are independent from the client-executed Claude-compatible
`WebSearch` and `WebFetch` tools. See
[Anthropic server web tools](docs/server-web-tools.md) for configuration,
version scope, result-size semantics, client/server selection, costs, and
troubleshooting.

## Tools extension

`AnthropicToolsExtension` is enabled when the provider and tool capability tags
are present.

It:

- converts request-bound schemas to Anthropic tools;
- reconstructs streamed `tool_use` input JSON;
- surfaces calls through assistant `metadata.tool_calls`;
- converts Core tool messages into Anthropic `tool_result` blocks;
- preserves tool IDs and display metadata across session reload.

Actual tools remain separate tool plugins.

## Reasoning extension

The reasoning extension contributes no request config or UI. It interprets
thinking and redacted-thinking blocks, streams visible reasoning, and
preserves signatures and complete native blocks needed for continuation.

`AnthropicReasoningControlsExtension` separately uses official model
capabilities or known Claude model fallbacks to expose exact mode and effort
options. Its settings are:

- `anthropic_reasoning_mode`;
- `anthropic_reasoning_effort`;
- `anthropic_reasoning_budget_tokens`;
- `anthropic_reasoning_display`.

See [Anthropic reasoning controls](docs/reasoning-controls.md) for capability
precedence, request mapping, compatible endpoint opt-in, and the complete
copyable `$variants` fallback.

Raw request options remain available as the final override. Manual thinking:

```json
{
  "request_options": {
    "thinking": {
      "type": "enabled",
      "budget_tokens": 1024
    }
  }
}
```

Adaptive thinking:

```json
{
  "request_options": {
    "thinking": {
      "type": "adaptive",
      "display": "summarized"
    },
    "output_config": {
      "effort": "high"
    }
  }
}
```

Raw beta context management remains available:

```json
{
  "betas": ["context-management-2025-06-27"],
  "request_options": {
    "context_management": {
      "edits": [
        {
          "type": "clear_thinking_20251015",
          "keep": "all"
        }
      ]
    }
  }
}
```

Register the request-options feature whenever these fields are used. The
provider reserves `messages`, `system`, and `stream`; unknown compatible
request fields are forwarded through the SDK body escape hatch.

The generic configuration UI exposes **Anthropic auth mode** for official
Anthropic endpoints with API key, Anthropic account, and Auto choices.
Compatible endpoints expose only API-key mode. The same declaration makes
`auth_mode` available through terminal `/set`.

## Native context management

`AnthropicCompactionExtension` owns automatic token-triggered compaction.
`AnthropicContextEditingExtension` separately owns thinking retention and
tool-use clearing.

Official model descriptors enable the applicable controls independently.
The extension schema remains opt-in, while the shipped direct Anthropic
configuration enables supported compaction, keep-all thinking retention, and
conservative tool-use clearing. The returned compaction block is preserved
exactly in provider-native history and reused on later requests.

See [Anthropic native context management](docs/context-management.md) for
settings, beta behavior, applied-edit metadata, complete iteration usage,
compatible endpoint opt-in, limitations, and the hosted continuation test.

## Prompt caching extension

Enable the official capability:

```json
{
  "capabilities": {
    "prompt_caching": true
  }
}
```

The extension defaults to:

```json
{
  "enable_prompt_caching": true,
  "prompt_cache_ttl": "5m"
}
```

`prompt_cache_ttl` accepts `5m` or `1h`. The extension adds top-level automatic
`cache_control` for the request only. It does not add cache markers to retained
native history. Explicit raw `request_options.cache_control` wins.

The provider also enforces Anthropic's cache-control budget on every outgoing
request: at most four blocks may carry `cache_control`, and a top-level
automatic `cache_control` occupies one of those slots. Block-level breakpoints
that accumulated in retained native history (for example `tool_result` blocks
stamped by tool plugins) are trimmed before sending: all of them when automatic
caching is active, otherwise only the last four in prefix order (tools, system,
then messages). Retained native history itself is never modified.

## Usage extension

`AnthropicUsageExtension` exposes:

- input, output, total, thinking, cache-read, and cache-creation tokens when
  reported;
- separate 5-minute and 1-hour cache-creation token counts;
- formatted token counts;
- cumulative input/output totals for a multi-generation tool turn;
- session-cumulative totals;
- stable turn IDs and terminal/tool-call state;
- stable turn totals used by performance extensions, including
  `DurationExtension` turn TPS;
- complete `usage.iterations` totals and separate compaction token classes.

The extension does not calculate monetary cost or estimate missing cached
tokens.

## Verification

Fast deterministic suite:

```bash
pytest plugins/anthropic-compatible/tests -q
```

Local Ollama:

```bash
pytest plugins/anthropic-compatible/tests \
  -m "integration and ollama and not slow_integration" -q
```

The normal local suite defaults to `qwen3.5:0.8b`. Override it with
`OLLAMA_ANTHROPIC_MODEL`.

Reasoning-effort effectiveness uses Granite 4.2 3B:

```bash
ollama pull granite4.2:3b
pytest \
  plugins/anthropic-compatible/tests/test_ollama_reasoning_effort_integration.py \
  -m "integration and ollama and slow_integration" -q
```

Override that model with `OLLAMA_ANTHROPIC_EFFORT_MODEL`.

Hosted Anthropic API-key tests:

```bash
pytest plugins/anthropic-compatible/tests \
  -m "integration and api and anthropic and not saved_credentials" -q
```

Hosted tests require `ANTHROPIC_API_KEY`. Set `ANTHROPIC_TEST_MODEL` to
override the discovered low-cost test model.

Hosted subscription OAuth user-agent acceptance uses a saved login instead
of an API key:

```bash
RUN_ANTHROPIC_SAVED_CREDENTIALS_TESTS=1 \
ANTHROPIC_TEST_CREDENTIALS_PATH="$HOME/.crystal/auth/anthropic-oauth.json" \
pytest \
  plugins/anthropic-compatible/tests/test_anthropic_oauth_user_agent_api_integration.py \
  -m "integration and api and anthropic and saved_credentials" -q
```

The test copies a valid saved login into a private temporary directory and
removes the copy afterward. Refresh the source login first if it expires
within ten minutes. It exercises model discovery and ordinary and streaming
Opus 5.5 requests through both transports, checking acceptance with the
configured or omitted user-agent and rejection with the older version.
Requests use adaptive thinking with low effort because Opus 5.5 does not
support `thinking.type: disabled`.

Native compaction requires a separate slow hosted run:

```bash
pytest \
  plugins/anthropic-compatible/tests/test_anthropic_compaction_api_integration.py \
  -m "integration and api and anthropic and slow_integration" -q
```

## Development documentation

See [development documentation](docs/development/index.md) for implementation
boundaries and the durable provider specification.