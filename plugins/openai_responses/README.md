# openai_responses

OpenAI Responses API bundle for the AI Agent Platform.

Use it when you want an OpenAI-backed agent with:

- plain chat over the Responses API
- OpenAI API-key auth, ChatGPT auth, or automatic fallback between them
- streaming and non-streaming replies
- direct-send image attachments
- upload-before-send image/PDF attachments
- tool calling
- reasoning controls and surfaced reasoning metadata
- usage and cost metadata in message/UI output
- verbosity controls for supported models
- flex processing controls with configurable timeout and retries
- prompt caching controls with a session-owned cache key
- native conversation compaction for longer sessions

Most users can think of this as a single plugin bundle that adds OpenAI
Responses support to the app. The package name for installation is
`openai_responses`.

It can also be paired with the `chatgpt-auth-app` application plugin so
Responses requests can use a saved ChatGPT login against the ChatGPT-hosted
endpoint.

For implementation and maintenance details — model discovery, reasoning
controls, cost estimation, bundle layout, and the native compaction
specification — see the [development documentation](docs/development/index.md).

## Install

From the repo root:

```bash
python -m pip install -e core/python
python -m pip install -e "plugins/openai_responses[dev]"
```

## Environment

- `OPENAI_API_KEY` is required unless you pass `api_key` directly in provider
  config and use `auth_mode: "api"`, or use `auth_mode: "auto"` with a valid
  saved ChatGPT login.
- For local use in this repo, keeping `OPENAI_API_KEY` in the repo root `.env`
  is the simplest setup.
- Do not commit real API keys into configs or docs.

The provider uses the official OpenAI SDK by default. Fixed runtimes that
cannot load the SDK's native dependency closure may set:

```json
{
  "provider_transport": "requests"
}
```

The requests transport supports API-key and ChatGPT-authenticated model
discovery, ordinary and streaming Responses calls, and tool loops. It does
not provide file uploads or async native-compaction calls.

Set `tls_ca_bundle` to a PEM bundle path when a Responses-compatible endpoint
uses a private or self-signed CA. This option applies only to
`provider_transport: "requests"` and keeps verification enabled. Without it,
requests uses its ordinary public CA trust behavior.

The provider defaults to `OPENAI_API_KEY` automatically, so `api_key` can be
omitted from config when the env var is present.

When `auth_mode: "chatgpt"` is selected, or when `auth_mode: "auto"` resolves
to ChatGPT because a valid saved login exists, the provider reads a saved
credential file instead of requiring `OPENAI_API_KEY`.

ChatGPT credential refresh and the shared Codex catalog fetch use an explicit
Certifi-backed SSL context for runtimes without an operating-system trust path.

API-key mode lists models from the configured API and enriches them with
capability data from the Codex catalog. ChatGPT mode lists visible entries from
that same catalog before or after login, without calling ChatGPT's own models
endpoint. A bundled copy is used if the live catalog cannot be loaded.

## Quickstart

This is the smallest useful terminal/app-layer config when you want basic
Responses chat with the whole `openai_responses` bundle loaded from its plugin
descriptor.

```json
{
  "plugin_cache_dir": "~/.crystal/cache/plugins",
  "plugins": [
    "path:/absolute/path/to/plugins/openai_responses"
  ],
  "providers": {
    "openai": {
      "provider": "openai_responses",
      "model": "gpt-5-mini",
      "timeout": 60
    }
  },
  "agents": {
    "default": {
      "provider": "openai"
    }
  }
}
```

Run the terminal app:

```bash
cd application/python
python -m agent_terminal_app --console --config /path/to/config_openai_responses.json
```

In config-aware UIs, the provider will try to populate the `model` selector
from the appropriate live catalog. Its one field filters discovered models and
offers a plugin-labeled custom model option when the entered ID is valid.
Web search also contributes a compact composer control.

## ChatGPT auth quickstart

This is the smallest useful config for OpenAI Responses with ChatGPT login
support.

It assumes:

- the `chatgpt-auth-app` application plugin is loaded
- the system-message feature is loaded
- any top-level `instructions` should come from the system-message feature
  rather than a provider-only `instructions` config key

```json
{
  "plugin_cache_dir": "${env:CONFIG_DIR}/.plugin_cache/plugins",
  "plugins": [
    "path:/absolute/path/to/plugins/openai_responses",
    "path:/absolute/path/to/plugins/chatgpt-auth-app",
    "path:/absolute/path/to/plugins/feature-system-message"
  ],
  "providers": {
    "openai": {
      "provider": "openai_responses",
      "model": "gpt-5",
      "auth_mode": "auto",
      "system_message_as_instructions": true,
      "strip_leading_system_or_developer_message": true,
      "system_message": "You are a precise assistant.",
      "timeout": 120
    }
  },
  "application": {
    "chatgpt_auth": {}
  },
  "agents": {
    "default": {
      "provider": "openai"
    }
  }
}
```

Then:

1. Run the app or terminal client.
2. Use the `chatgpt_auth` application actions:
   - `Sign in with ChatGPT`
   - `Show ChatGPT login status`
   - `Cancel ChatGPT login`
   - `Log out of ChatGPT`
3. After login succeeds, `auth_mode: "auto"` will use ChatGPT-backed auth when
   available and fall back to API-key mode otherwise.

## Full bundle example

Reasoning request shaping depends on the request-options feature, and tool usage
depends on loading one or more tool plugins. This example shows the intended
combination.

```json
{
  "plugin_cache_dir": "~/.crystal/cache/plugins",
  "plugins": [
    "path:/absolute/path/to/plugins/openai_responses",
    "plugins.request_options_feature.RequestOptionsFeature",
    "plugins.math_tools.MathTools"
  ],
  "providers": {
    "openai": {
      "provider": "openai_responses",
      "model": "gpt-5-mini",
      "api_key": "${env:OPENAI_API_KEY}",
      "base_url": "https://api.openai.com/v1",
      "auth_mode": "api",
      "timeout": 120,
      "enable_flex_processing": false,
      "flex_timeout_seconds": 300,
      "enable_flex_retries": true,
      "flex_max_retries": 2,
      "attachment_upload_mode": "upload_before_send",
      "enable_prompt_cache_key": true,
      "enable_prompt_cache_retention_24h": false,
      "reasoning_effort": "low",
      "reasoning_summary": "concise",
      "verbosity": "high"
    }
  },
  "agents": {
    "default": {
      "provider": "openai"
    }
  }
}
```

What this enables:

- OpenAI Responses chat
- reasoning controls and reasoning metadata on assistant messages
- tool schema injection and tool-call handling
- usage and cost metadata
- GPT-5 verbosity controls
- flex processing controls for supported OpenAI accounts
- Fast mode controls for both API-key and ChatGPT-backed requests
- prompt caching settings plus a regenerate-key session action
- a native compaction session action for longer conversations

## ChatGPT auth mode

The bundle supports three auth modes:

- `api`
  - use `api_key` or `OPENAI_API_KEY`
  - use the normal OpenAI API base URL
- `chatgpt`
  - use saved ChatGPT login credentials
  - use the ChatGPT-hosted Responses endpoint
- `auto`
  - use ChatGPT when a valid saved login exists
  - otherwise fall back to API-key mode

Relevant keys:

- `auth_mode`
- `provider_transport`
- `chatgpt_credentials_path`
- `chatgpt_base_url`
- `chatgpt_account_id`
- `strip_leading_system_or_developer_message`

See [Model discovery](docs/development/model-discovery.md) for the API and
ChatGPT picker sources and catalog fallback behavior.

Defaults:

- ChatGPT base URL defaults to `https://chatgpt.com/backend-api/codex`
- saved credentials default to `CONFIG_DIR/auth/chatgpt-auth.json` when the
  auth feature can discover `CONFIG_DIR` from runtime env

### System prompt placement for ChatGPT mode

For the ChatGPT endpoint, the recommended shape is the default one:

- keep `system_message_as_instructions` unset (`false`)
- let the system-message feature render the prompt as the leading
  `system` message in the request `input`
- avoid a provider-only `instructions` config key

A leading message in `input` is part of the cached prompt prefix. GPT-6.2
models bill the top-level `instructions` field at the uncached input rate on
every request, so a prompt sent there is paid for again on each step; the
same text as a leading `developer`/`system` message in `input` is cached from
the second request on. The provider keeps the leading message in `input` for
both API and ChatGPT auth modes, and native compaction sends it the same way.

`system_message_as_instructions: true` still compiles the prompt into
`state["request"]["instructions"]`; use it only for an endpoint that requires
top-level instructions and does not cache `input` prefixes.

### Migrating older sessions

If older session histories contain a leading provider-native `system` or
`developer` message that should no longer be sent (for example when explicit
top-level `instructions` replace it), enable:

- `strip_leading_system_or_developer_message: true`

When enabled, the provider drops the first native message only if its role is
`system` or `developer` before sending the request.

## Features

### Tools

Load one or more tool plugins, and the bundle will pass their schemas to the
Responses API and surface tool calls/results in the normal tool loop.

### Image attachments

The bundle supports two attachment paths for images:

- direct send through Responses `input_image` items
- upload-before-send through the OpenAI Files API, followed by Responses `file_id` references

Direct-send image shapes:

- `multipartContent[].content.url` with `http://` or `https://` image URLs
- `multipartContent[].content.url` with `data:image/...` URLs
- `multipartContent[].content.data_base64` plus `mime_type`, which the provider
  converts into a `data:` URL before sending

When `attachment_upload_mode: "upload_before_send"` is enabled, inline image
attachments are uploaded first and then sent as `input_image` items using
OpenAI file references.

### PDF attachments

PDF attachments are supported only when
`attachment_upload_mode: "upload_before_send"` is enabled.

Supported PDF input shapes:

- `multipartContent[].content.url` with `data:application/pdf;base64,...`
- `multipartContent[].content.data_base64` plus `mime_type: "application/pdf"`

In this mode, the provider uploads the PDF through the OpenAI Files API and
sends the Responses request using an `input_file` item with a `file_id`
reference.

Explicit upload actions are still follow-up work for Stage 3.

When the package is loaded through its plugin path, it also exposes the
`openai_responses_attachments` provider extension. That extension:

- advertises upload UI for supported attachment types
- exposes `store_attachment`, `delete_attachment`, and `download_attachment`
  actions backed by the application-owned session asset store
- lets clients upload an attachment once, send it later via `asset_ref`, and
  download the same stored asset again from message history

### Reasoning

Reasoning controls are available through:

- `reasoning_effort`
- `reasoning_summary`
- `reasoning_context`, presented in session settings as reasoning retention

To use those options, also load
`plugins.request_options_feature.RequestOptionsFeature`.

When the reasoning extension is active, it also requests
`include: ["reasoning.encrypted_content"]` so OpenAI reasoning items can be
preserved in raw metadata for future native replay.

### Usage

Usage metadata is attached to assistant messages, including formatted prompt,
completion, cached-token, and cost fields. This is useful in the terminal UI
and other clients that render message footers or status bars.

API-backed turns label monetary values as `cost`. ChatGPT-backed turns use the
same configured API pricing tables for estimation and therefore label their
message-footer values as `estimated cost` and `estimated turn`.

### Prompt caching

Prompt caching controls are available through:

- `enable_prompt_cache_key`
- `prompt_cache_key`
- `enable_prompt_cache_retention_24h`
- `prompt_cache_mode`
- `prompt_cache_ttl`
- `prompt_cache_breakpoints`
- `prompt_cache_tool_output_breakpoint`

When prompt cache key support is enabled:

- new sessions automatically receive a generated session-owned key
- older sessions missing a key are repaired on first request
- forked sessions keep the same key by default
- users can manually edit the key through normal session settings
- users can regenerate the key from the action button placed directly below
  the cache-key field in session settings

By default, prompt cache key support is enabled when this extension is loaded.
Set `enable_prompt_cache_key: false` if you want to turn off automatic
session-owned key generation and request injection.

When the effective auth mode selects the ChatGPT endpoint:

- `prompt_cache_key` behavior remains available
- `prompt_cache_retention: "24h"` is suppressed automatically even if
  `enable_prompt_cache_retention_24h` is `true`

#### Cache mode, TTL and explicit breakpoints (API-key mode, GPT-5.6 and later)

The OpenAI prompt cache breaks at the end of the latest user message, the last
tool response and the initial developer block (implicit mode). Three opt-in
controls shape it for API-key requests on GPT-5.6+ models. They are **never
sent to the ChatGPT endpoint**: on 2026-12-02 the endpoint answered
`400 "prompt_cache_options is not supported on this model"` and
`400 "prompt_cache_breakpoint is not supported on this model"` on
gpt-5.6-luna, gpt-6.1-terra and gpt-6.2-sol (a breakpoint on a tool output is
`unknown_parameter`), so ChatGPT-backed requests stay implicit-only, like the
Codex CLI. Older models and invalid values are left untouched as well:

- `prompt_cache_ttl`: `30m` or `12h`, sent as `prompt_cache_options.ttl`.
  `12h` keeps cache entries for a longer minimum lifetime; API-key requests pay
  a higher write rate for it.
- `prompt_cache_mode`: `implicit` (default) or `explicit`. `explicit` sends
  `prompt_cache_options.mode = "explicit"`, so only the breakpoints below are
  written and looked up; with no breakpoints the request then uses no cache.
- `prompt_cache_breakpoints: auto`: marks the end of the initial developer
  block and the last user message with `prompt_cache_breakpoint`, within the
  four-write budget (three in implicit mode, the implicit breakpoint uses one).
- `prompt_cache_tool_output_breakpoint: true`: also marks the latest tool
  output. The Responses API documents breakpoints on text blocks only; verify
  the endpoint accepts this before relying on it.

Breakpoints are placed on the outgoing copy only (through the core's
`prepare_request` hook), on the rendered system prompt, and are never stored in
the session's native history. API-key requests pay cache writes at 1.25×
(`30m`) or 2.5× (`12h`); ChatGPT-backed requests have never reported
cache-write charges (`cache_write_tokens` stays 0).

`scripts/benchmark_prompt_cache.py probe` re-checks what the endpoint
accepts (five small requests on one model line) and `run`/`report` measure the
variants against each other; see the script's `--help` for the cost. Re-run
the probe before relying on the explicit controls in ChatGPT mode.

#### Cache accounting: new input, waste, efficiency

Every response is accounted against the previous request of the same session
with six values — three raw and three derived:

| value | formula | meaning |
|---|---|---|
| input | `I_k` | the request's input tokens |
| cached | `C_k` | tokens the backend served from the prompt cache |
| new | `I_k − max(baseline, C_k)` | the input the request added; what a cache must write |
| uncached | `I_k − C_k` | tokens processed at the full input price |
| waste | `I_k − new − C_k` | input the session had already sent, processed again |
| efficiency | `new / uncached` | share of uncached processing that was genuinely new |

The baseline is the previous request's input, or 0 for the first request of a
session, after a model switch, after an input shrink (compaction, history
edits) and when more than the cache TTL passed since the previous request:
the implicit cache's **30-minute TTL** is assumed, so input last sent more
than 30 minutes earlier is new input again, not waste (items stamped before
`usage_timestamp` existed never reset on time; both scripts take
`--ttl-minutes` / `--cache-ttl-minutes`). The computed new tokens are stored
as `new_tokens`; the footer's `cache write:` shows the backend-reported
`cache_write_tokens` when the backend reports a write charge, otherwise the
new tokens. The cost-tracking plugin's status bar shows the session totals
`cache write:`, `waste:` and `cache eff:` (store-backed, only for providers
that report the terms). The usage journal records `uncached_tokens`,
`new_tokens`, `waste_tokens` and `cache_efficiency` per request.

`scripts/reconstruct_chatgpt_api_equivalent_usage.py` computes the same terms
for every journal row (including records written before the fields existed)
and writes `cache_sessions.csv`, `cache_models.csv`, `cache_days.csv`,
`cache_totals.csv` and `cache_stats.md` for the whole journal, and the same
files prefixed with `<period>.` for every `--period` (rows are accounted over
the whole journal before the period is cut, so sessions keep their baseline
at the period boundary). The CSVs also carry the waste priced at the input
instead of the cached rate. The journal has the backend's cached-token counter
on every record but no request content, so the statistics document states
that prefix stability is not verified for these rows and lists, per model,
how many sizeable multi-request sessions received cached tokens at all.

`scripts/cache_stats.py` does the same from the request debug log and writes
`cache_requests.csv`, the tables and `cache_stats.md` with the prefix-stability
facts from the log. The debug log only reaches back as far as it exists:
`--period NAME=FROM=TO` adds earlier periods from the usage journal to
`cache_periods.csv`:

    python scripts/cache_stats.py --out-dir out/cache --since 2026-12-01
    python scripts/cache_stats.py --out-dir out/cache \\
        --period "sep_oct=2026-09-24T00:00:00+02:00=2026-10-24T00:00:00+02:00"

The evidence report sent to the backend operator is a one-off prepared from
these outputs; it is not generated by the plugin.

Both scripts render through `openai_responses_plugins.cache_report`.

### Previous response continuation

`enable_previous_response_id` continues each request from the response that
produced the session's last output instead of replaying the whole history: the
request carries `previous_response_id` and only the input items after that
output (the last assistant message, or the last `function_call` when the
response asked for tools; reasoning items before it belong to that response).
The backend has the earlier context through the response, and the usage's
cached tokens show what it served — the continuation Codex CLI relies on.

The trimmed input is request-only; the session history is unchanged, and a
session's first request (or a last output without a response id) sends the
full history as before. Over HTTP the option needs an API key (the response
must be stored for the id to resolve; `store` keeps its default). The ChatGPT
(Codex) endpoint rejects the parameter over HTTP (`400 "Unsupported parameter:
previous_response_id"`); there the continuation is only available on the
[WebSocket transport](#websocket-transport), which is where it matters: on
gpt-6.2-sol the HTTP path serves a few percent of the expected cached tokens
while the WebSocket continuation serves nearly all of them.
`show_previous_response_ui: false` hides the checkbox everywhere.

### WebSocket transport

`provider_transport: "websocket"` sends `response.create` frames over the
Responses WebSocket instead of posting to `/responses`: the ChatGPT Codex
endpoint with ChatGPT auth (`wss://chatgpt.com/backend-api/codex/responses`,
the transport Codex CLI uses) or `wss://api.openai.com/v1/responses` with an
API key — both speak the same protocol. **Default for ChatGPT auth**: on that
backend HTTP serves almost none of the expected prompt cache on gpt-6.x
(0–17 % measured) while the socket with continuation serves 99 %; API-key
requests keep HTTP (`sdk`), where the public API's cache already works
(100 % measured). Set `provider_transport: "sdk"` to keep a ChatGPT-auth
agent on HTTP. The provider keeps one connection per
session in the application runtime store, reuses it for later turns, and feeds
the same `response.*` events into the pipeline, so usage, prompt-cache
accounting, the request debug log and tool calls are unchanged. It is a
streaming transport (the non-streaming `call_api` refuses it). Nothing is ever
sent over HTTP while it is selected: a failed connection is a request error,
not a fallback.

On the socket, `enable_previous_response_id` defaults to **true** (Codex
behaviour; over HTTP it defaults to false). Later turns then send
`previous_response_id` plus only the new items — for tool calls the
`function_call_output` alone — which is what makes the backend serve the
cached prefix; set it to `false` to send the full history every round (the
cache then behaves roughly as over HTTP). The continuation state is bound to
the connection: after a reconnect or a restart the provider sends the full
history once — served from the cache through the session routing ids when the
prefix is large enough for the model — and a continuation the backend cannot
resolve (`Invalid previous_response_id`) is retried the same way. The session-settings
checkbox reflects the effective default.

A continuation is only valid while the history up to that response is
unchanged: `previous_response_id` makes the server rebuild the context from
the response's own input and output, so the provider continues only when the
client's history up to the response's last output item still is what it was
when the response completed. Every response records a digest of that context
on its output items; when the current history no longer matches — after
deleting a prefix, modifying an earlier message, manual compaction, restoring
a snapshot, any edit before the latest response — the next request starts a
new chain with the full history on the pooled connection (served from the
cache through the session routing id). Appending user messages or tool
outputs keeps chaining, and so does editing the last user message, which is
sent as input. A cancelled request drops its socket and is never continued
from; restarting with the same or an edited message sends the full history.
Responses without a digest (sessions written before this, output of
cancelled streams) are not continued. The same rule applies to the HTTP
continuation. `websocket_warmup: true` (default `false`) additionally opens a session's
connection with a `generate: false` request that ingests the static prefix
(one extra request per new connection, recorded as a `warmup` transport
event). Measured on both backends, the request right after it is still not
served from the cache, so it is not part of the default; it is kept for
experimenting with the backend's prefill behaviour.

On the public API the warm-up is accepted but does not pre-populate the cache
(the first real request is still uncached); on the ChatGPT endpoint it does,
when the static prefix is large enough for the model (gpt-6.2-sol caches
nothing below ≈4–5.5k tokens).

Only what the transport needs goes on the wire: the handshake carries
`Authorization` (and the ChatGPT account headers in ChatGPT mode), the frames
carry the same payload as the HTTP request plus `stream` and, when
continuing, `previous_response_id`. Codex's client identity (`originator`, its User-Agent,
session ids) and its `client_metadata` are not required by the endpoint and
are not sent; `websocket_extra_headers` and `websocket_client_metadata` add
specific entries when you want to experiment. The request debug log records
`transport` on each response and `connection`, `warmup` and `retry` transport
events (reused connection, continuation, input item counts).

The handshake also carries a `session_id` header (a deterministic UUID
derived from the session's prompt cache key; `chatgpt_session_headers: false`
disables it). The backend routes prompt-cache lookups by it: a new connection
that presents the same id lands on the cache the previous connection filled,
so the full-history request after a restart, a reconnect or the hourly
connection cap is served (98 % measured, versus almost nothing without it).
The same header is sent on ChatGPT HTTP requests, where it alone lifts the
HTTP path from 20–30 % to 89–99 % of rounds served (`conversation_id` and
`x-client-request-id` add nothing and are not sent). It carries no client
identity (no `originator` or Codex User-Agent).

The server closes idle connections (within minutes) and caps them at 60
minutes. A request that finds such a socket — or a connection that drops
before any event arrived — is retried once on a fresh connection with the
full history (a `websocket_reconnect` transport event); a drop after events
started streaming is a request error (or a `stream_recovery` retry when that
opt-in is on). Idle pooled connections are closed after
`websocket_idle_timeout_ms`.

Caveats: the ChatGPT endpoint is undocumented and may change; a custom
`chatgpt_base_url`/`base_url` must speak WebSocket for the transport to work.

### Request debug log

The request debug log extension is off by default and writes a content-free
fingerprint of every outgoing request plus the backend cache report, so cache
misses can be traced without logging conversations.

- `enable_request_debug_log`
- `request_debug_log_path`
- `request_debug_log_keep_content`

When enabled, each request appends one `request` record to the NDJSON file
(default `~/.crystal/logs/openai_responses_requests.ndjson`). The fingerprint
is taken from the core's `prepare_request` hook, so it covers the final inputs
including everything features added (the rendered system prompt) and the
payload parameters at that point (`reasoning`, `include`, `prompt_cache_options`,
...; `stream` is added later by the provider). Per input item it stores a
role, type, SHA-256 digest and length; plus digests of `instructions`, `tools`
and the other payload parameters; and a `prefix` block comparing the request
with the previous request of the same session seen by the process.
`prefix.kind` is `first`, `append_only`, `truncated` or `modified`;
`changed_at` is the first input item whose digest differs, and
`tools_changed`, `instructions_changed` and `params_changed` list the other
prefix components that moved.

Retries and failures inside the provider (terminal-error retries, stream
recovery, ChatGPT auth recovery, attachment re-uploads) are kept in request
state and written as `transport` records (`kind` `retry` with the `reason`, or
`failed`) with the response. Each response appends exactly one `response`
record with the same `debug_id`, the number of attempts, the backend-reported
`cached_tokens`, cache writes (including the `ttl_30m_tokens`/`ttl_12h_tokens`
split when the backend reports it), the hit ratio and a `verdict` (`hit` >=
75%, `partial` >= 10%, `miss` below). `summarize_request_debug_log` joins both
and counts verdicts per model split by whether the client-side prefix was
stable, changed, or this was the first request seen for the session: misses
with a stable prefix point at the backend or transport, misses with a changed
prefix point at this client.

Set `request_debug_log_keep_content: true` only for local debugging; it writes
the prompt content in clear text.

### Flex processing

Flex processing controls are available through:

- `enable_flex_processing`
- `flex_timeout_seconds`
- `enable_flex_retries`
- `flex_max_retries`

When flex processing is enabled, the extension writes request overrides so the
provider can apply `service_tier: "flex"`, the configured timeout, and the
configured retry policy on both streaming and non-streaming Responses calls.

When the effective auth mode selects the ChatGPT endpoint, flex processing is
disabled automatically even if the config flags are set. The ChatGPT-hosted
endpoint does not support this OpenAI API feature.

### Verbosity

`verbosity` controls the Responses `text.verbosity` option for supported
models. The control is available unless the Codex catalog explicitly disables
it, and the setting is only sent when explicitly configured.

Verbosity and Reasoning Effort are both pinned to the composer by default
when available. The text-lines icon identifies Verbosity; the sliders icon
identifies Reasoning Effort. Both controls are also in Session Settings.

### Native compaction

The bundle supports two native compaction paths:

- automatic request-time compaction on ordinary Responses requests;
- a manual session action that compacts all history or a visible prefix.

Both preserve provider-native continuation data for future Responses turns.
They are intended for context maintenance, not for producing a human-readable
summary message.

## Configuration reference

Configuration is a flat dict shared across the provider and enabled extensions.

### Provider keys

- `provider`: must be `openai_responses` in app-layer provider config
- `model`: required model id
- `auth_mode`: optional, one of `api`, `chatgpt`, `auto`; defaults to `api`
- `api_key`: optional if `OPENAI_API_KEY` is set or ChatGPT auth is used
- `base_url`: optional, defaults to `https://api.openai.com/v1`
- `api_base_url`: optional explicit base URL for API-key mode
- `chatgpt_base_url`: optional, defaults to `https://chatgpt.com/backend-api/codex`
- `model`: the model id sent in the request. Required when the provider is
  initialized; an agent whose runs always pass `model` as a request-scoped
  override (headless SDK/CLI `overrides`) may omit it, because the session a
  run creates is built with the run's overrides
- `chatgpt_credentials_path`: optional path to saved ChatGPT credentials
- `chatgpt_account_id`: optional explicit ChatGPT account id override
- `chatgpt_session_headers`: defaults to `true`; sends the `session_id`
  routing header derived from the session's prompt cache key (see
  [WebSocket transport](#websocket-transport)); it is what makes both the
  socket and HTTP paths hit the backend's prompt cache
- `chatgpt_originator`: optional `Originator` header value for ChatGPT-authenticated requests; missing or blank values omit the header
- `strip_leading_system_or_developer_message`: optional compatibility flag for migrated sessions
- `enable_openai_automatic_compaction`: optional, defaults to `false`; enables request-time context compaction
- `openai_compaction_trigger_tokens`: optional automatic compaction threshold, defaults to `200000`
- `compaction_model`: optional model id for native compaction; leave empty or omit it to use `model`
- `use_chatgpt_auth_for_compaction`: optional, defaults to `true`; set to `false` to force manual native compaction onto the API endpoint
- `use_compaction_placeholder_transcript`: optional, defaults to `false`; set to `true` to show compacted native ranges as a single visible placeholder message instead of rebuilding the compacted native output directly
- `timeout`: optional request timeout in seconds, defaults to `60`
- `provider_transport`: unset means `websocket` for ChatGPT auth and `sdk`
  otherwise; `sdk` or `requests` for HTTP, `websocket` for the
  [WebSocket transport](#websocket-transport) (ChatGPT or API-key auth;
  streaming requests only)

### WebSocket keys

`websocket_warmup`, `websocket_extra_headers`, `websocket_client_metadata`
and `websocket_idle_timeout_ms` only apply on the WebSocket transport. On it,
`enable_previous_response_id` defaults to true (see "Previous response keys").

Compatible with the default socket, verified through the application path:
plain turns, tools (the tool output continues from the `function_call`
response), native compaction (compaction requests still go over HTTP; the
next turns continue on the socket), fast mode (`service_tier` rides in the
frame; the backend answers as over HTTP), usage journal and rate-limit
capture (from the `codex.rate_limits` event — the socket carries no
`x-codex-*` rate-limit headers, so the limits recorded in
`chatgpt-rate-limits.json` and the usage journal come from that event with
the source `codex.rate_limits`), automatic compaction (the server compacts
the chained context itself; the usage's input drops on the following turn,
the turns keep chaining, and the server's compaction items are never
replayed as input) and manual compaction (which changes the history and
therefore starts a new chain). File uploads keep using HTTP; the frames
carry the same attachment items as the HTTP request.

- `websocket_warmup`: defaults to `false`; `true` opens a session's connection
  with a `generate: false` prefix request so the first real request continues
  from it
- `websocket_extra_headers`: string-to-string mapping of extra handshake
  headers (default: only `Authorization` and the ChatGPT account headers)
- `websocket_client_metadata`: string-to-string mapping added as
  `client_metadata` to every frame (default: none)
- `websocket_idle_timeout_ms`: pooled connections idle longer than this are
  closed before their next use; defaults to `3600000` (60 minutes — the server
  keeps idle connections for 20+ minutes and caps a connection's age at 60,
  after which the next request reconnects and sends the full history once)

### Attachment keys

- `attachment_upload_mode`: `direct` or `upload_before_send`; defaults to `direct`

Use `upload_before_send` when you want the provider to upload inline image or
PDF attachment data through the OpenAI Files API before the Responses request.
PDF support is only available in this mode.

### Flex processing keys

- `enable_flex_processing`: enable `service_tier: "flex"` for Responses calls
- `flex_timeout_seconds`: per-request timeout to apply when flex is enabled; defaults to `300`
- `enable_flex_retries`: enable request-scoped retries for flex calls; defaults to `true`
- `flex_max_retries`: max retry count when flex retries are enabled; defaults to `2`

Note: flex processing is ignored automatically when the effective auth mode
selects the ChatGPT endpoint.

### Fast mode

Set `fast_mode_tier` to `fast` or `ultrafast` to request a speed tier with
API-key or ChatGPT auth. By default the setting is unset, and Fast mode
leaves `service_tier` alone. Select **Off** (`none`) to override a tier set
by the agent. Flex processing is configured separately.

For an existing config, replace `enable_fast_mode: true` with your chosen
`fast_mode_tier`. The old switch is ignored. If your config sets a tier
with the old switch off, remove the tier or set it to `none` to keep it off.

Wire values by tier and auth mode:

| Config tier | API auth wire value        | ChatGPT auth wire value    |
| ----------- | -------------------------- | -------------------------- |
| `fast`      | `service_tier: "fast"`     | `service_tier: "priority"` |
| `ultrafast` | `service_tier: "ultrafast"` | `service_tier: "ultrafast"` |

The ChatGPT backend only accepts the legacy `priority` name for the fast
tier (sending `fast` fails with `400 Unsupported service_tier`), while the
official API accepts `fast` (live-verified). The ultrafast tier uses the
same `ultrafast` wire value on both backends.

The usage footer renders `tier: fast` / `tier: ultrafast` (or the legacy
`tier: priority` report) when OpenAI reports that tier, and cost estimation
uses the matching tier pricing when the checked-in or manual pricing data
defines it. A reported `ultrafast` tier resolves the exact `ultrafast`
prices when published, and falls back to the `ultrafast_list` (list) prices
for models that only publish split `ultrafast list` / `ultrafast promotion`
rows — the promotion price is never applied implicitly. The footer also
renders `mode: pro` when the response reports `reasoning.mode: "pro"` (Pro
reasoning mode, see below).

Note: the ChatGPT endpoint may not report the applied tier correctly —
saved-login runs on `gpt-6.2-sol` (2026-11-21) had `priority` and
`ultrafast` requests accepted but reported as `default`. Verify tier
behavior with the latency check in the benchmark suite (see
`benchmark/README.md`), not only with the reported tier. Upstream's model
catalog stopped advertising `ultrafast` for any model on 2026-09-21 while
the pricing pages kept publishing ultrafast rows, so tier availability can
shift independently of prices.

Pro reasoning mode (`reasoning_mode: "pro"`) is a nested reasoning control and
is independent of Fast mode's service tier. Both can be enabled
at the same time on GPT-5.6 models with API auth; they touch different parts of
the outbound payload and neither overwrites the other. Pro mode is API-only
(see "Pro mode billing" below for the auth-mode gating).

## Model update maintenance

When OpenAI publishes new models, changes prices, or the upstream Codex CLI
changes instruction templates, this package needs a recurring refresh. The
full runbook lives in
[docs/development/model-update.md](docs/development/model-update.md) and
covers the model and pricing snapshot refresh scripts, instruction-template
drift checks and imports, model capabilities, default-config updates,
cleanup of hardcoded model references, and the verification slices to run.

The two snapshot refresh commands are:

```bash
python plugins/openai_responses/scripts/refresh_openai_responses_models.py
python plugins/openai_responses/scripts/refresh_openai_responses_pricing.py
```

For a full model update, ask an agent to follow the runbook, for example:

> OpenAI released new models. Follow
> `plugins/openai_responses/docs/development/model-update.md` to refresh the
> model and pricing snapshots, check upstream Codex instruction-template
> drift, import any changed templates, verify model capabilities and default
> configs, apply the runbook's cleanup steps, and run the verification
> slices. Report credential-gated tests that could not run.

## Benchmark script

The repo includes a benchmark helper at
`plugins/openai_responses/benchmark/run_openai_responses_tier_matrix.py`.
See `plugins/openai_responses/benchmark/README.md` for the benchmark tooling
guide.

Useful options:

- `--model` or `--models`
- `--repeat`
- `--execution-mode sequential|parallel`
- `--run-scope api|chatgpt|both`
- `--desired-input-tokens`
- `--desired-output-tokens`

The script saves a text artifact under `artifacts/` containing:

- the benchmark configuration
- one section per model/tier/repeat run
- actual usage and duration metrics
- aggregate summaries per model/tier row

### Reasoning keys

These require `plugins.request_options_feature.RequestOptionsFeature` to be
loaded.

- `reasoning_effort`: the selected model's Codex catalog options. If unknown,
  the choices are `none`, `low`, `medium`, `high`, `xhigh`, and `max`. An
  explicit no-effort declaration hides the control. Codex's `ultra` mode
  is not supported. Leave the setting unset to use the provider's default.
- `reasoning_summary`: one of `auto`, `concise`, `detailed`
- `reasoning_mode`: optional string enum `["pro"]`, GPT-6.2 family
  (Sol, Astra), GPT-6.1 family (Sol, Terra), GPT-6 family (Astra, Sol,
  Luna) and the GPT-5.6 family (Sol, Terra, Luna, and the bare `gpt-5.6`
  alias). API-only: hidden when `auth_mode` is `chatgpt`.
- `reasoning_context`: optional string enum `["auto", "current_turn",
  "all_turns"]`, GPT-5.6-and-later numeric GPT families.
- `show_reasoning_context_footer`: set to `false` to keep reasoning-context
  behavior and metadata while hiding its assistant-message footer.

See [Reasoning controls](docs/development/reasoning-controls.md) for the full
shaping rules, silent-drop behavior, metadata footers, Pro mode billing, and
the `request_options.reasoning.*` expert escape hatches.

### Verbosity keys

- `verbosity`: one of `low`, `medium`, `high`
- `show_verbosity_ui`: set to `false` to hide the verbosity selector in UI

The catalog's verbosity default, when shown, is informational. Leave the
setting unset to omit `text.verbosity`. In Session Settings, clear an override
to restore the agent setting if one exists, or return to the provider default
otherwise. The same applies to reasoning effort.

### Usage keys

- `pricing_snapshot_path`: optional override for the checked-in pricing snapshot
- `show_usage`: set to `false` to hide usage footer/status UI elements
- `usage_message_footer_fields`: optional list that filters message-footer
  fields while preserving plugin-defined order. Supported values are `input`,
  `cached`, `uncached`, `cache_write`, `estimated_cached`, `completion`,
  `auth`, `tier`, `mode`, `cost`, `turn_cost`, `turn_reasoning`, `turn_input`,
  `turn_cached`, and `turn_output` (`estimated_cache_write` is accepted as
  the former name of `uncached`, `new_tokens` as a former name of
  `cache_write`). Omitting the key preserves the
  complete existing footer; an empty list hides message-level usage while
  allowing the status total.
- `show_usage_status_total`: set to `false` to hide cumulative cost from the
  chat status bar while retaining selected message-footer usage
- `show_estimated_cached_tokens`: set to `true` to show the estimated cached-token
  footer for ChatGPT-backed responses that did not report cached tokens
- `show_openai_auth_mode`: set to `true` to show the effective auth mode (`API` or `ChatGPT`) in usage footers

The message footer shows `cached:` from the backend-reported counter in both
auth modes, `uncached:` (input minus cached) and one `cache write:` field: the
backend-reported write charge when the backend reports one (API-key requests),
otherwise the tokens the request added (`usage_cache_write_effective`). In
ChatGPT mode the API-equivalent write charge is modeled as the uncached input
of requests with at least 1,024 input tokens (metadata
`usage_cache_write_tokens_modeled`).
ChatGPT-backed Responses usage prices the backend-reported `cached_tokens`
counter. Responses without that counter fall back to a turn-aware estimate of
the cached tokens. The usage extension also surfaces `usage_reasoning_mode` metadata
and a `mode: pro` footer entry when the response reports
`reasoning.mode: "pro"`. See [Cost estimation](docs/development/cost-estimation.md)
for the pricing snapshot format, token-bucket splitting, ChatGPT cached tokens,
and explicit cache boundaries.

### Prompt caching keys

- `enable_prompt_cache_key`: defaults to `true`; set to `false` to disable automatic session-owned prompt cache keys
- `prompt_cache_key`: optional manual cache key override shown in normal session settings UI
- `enable_prompt_cache_retention_24h`: set to `true` to send `prompt_cache_retention: "24h"`

Note: `enable_prompt_cache_retention_24h` is ignored automatically when the
effective auth mode selects the ChatGPT endpoint.

### Previous response keys

- `enable_previous_response_id`: unset means `true` on the WebSocket transport
  (the ChatGPT-auth default) and `false` over HTTP; an explicit value wins.
  Sends `previous_response_id` with only the input items after the session's
  last output. With ChatGPT auth over HTTP the parameter is never sent (the
  endpoint rejects it) and the checkbox is hidden
- `show_previous_response_ui`: set to `false` to hide the session-settings checkbox

### Tools

Tool schemas come from loaded tool plugins such as `plugins.math_tools.MathTools`.

No extra config key is required beyond loading tools in the application.

### Native compaction

Enable automatic compaction with:

```json
{
  "enable_openai_automatic_compaction": true,
  "openai_compaction_trigger_tokens": 200000
}
```

Ordinary Responses requests then include:

```json
{
  "context_management": [
    {
      "type": "compaction",
      "compact_threshold": 200000
    }
  ]
}
```

OpenAI may return one or more opaque `compaction` output items alongside the
normal answer. These items remain in canonical provider-native history and are
replayed on later turns.

`request_options.context_management` runs later and replaces the generated
value, preserving the standard raw request escape hatch.

Automatic compaction is disabled in the shipped default configuration. Session
settings expose both its enable toggle and token threshold (default `200000`).
Users may opt in for a selected model regardless of authentication mode; the
provider reports an error if the upstream endpoint rejects the request.
On the WebSocket transport the server compacts its chained context itself: once
the context crosses the threshold the response carries a `compaction` item and
the following turn's input drops accordingly (measured: 90k to 25k, 122k to
440 tokens) while the turns keep chaining; the server's compaction items are
kept in the native history and never replayed as input. Manual compaction
rewrites the history, so the next request starts a new chain from the
compacted history instead of continuing from a response that predates it.


OpenAI reasoning retention is configured separately with:

```json
{
  "reasoning_context": "all_turns"
}
```

The shipped default configuration makes `all_turns` explicit for
GPT-5.6-and-later numeric model families. OpenAI Responses currently has no
independent native strategy equivalent to Anthropic tool-use clearing.
`truncation: "auto"` is not exposed as such because it is a different
context-overflow behavior.

Manual compaction remains available:

The bundle exposes an application-owned session action with id
`compact_native_history`. It starts native compaction in the background and
returns promptly, rewrites provider-native history after the provider call
completes, and rebuilds the visible transcript from the compacted native
output.

Users can compact the complete visible history, provide an explicit exclusive
end index, or invoke `OpenAI compaction up to here` from an individual
message. The message-level action includes the selected message in the
compacted prefix and uses the same background operation.

While compaction runs, a dismissible warning banner reports the current phase
and elapsed time approximately every 15 seconds and offers a `Cancel compaction`
action. Canceling stops the operation; the session is not changed.

You cannot start compaction while a request is running for the same session,
and you cannot start a request while compaction is running.

Successful completion updates the session and leaves a dismissible success
banner. Provider, output-validation, and concurrent-history failures leave a
dismissible persistent error banner with a Retry action.

A successful compaction commit creates a full session snapshot immediately
before the compacted state is saved:

```text
Before compacting conversation [:277]
```

Cancellation, provider failure, application interruption, and conflicting
commits do not retain an automatic compaction snapshot. Automatic snapshots
are enabled by default and are not pruned or limited. See the
[session snapshot guide](../../application/python/docs/session-snapshots.md)
for storage, restoration, and manual deletion.

The synchronous provider-extension compatibility action remains available as
`compact_native_history_sync`, but it has no default UI element.

If you prefer the older placeholder-style transcript behavior, enable:

- `use_compaction_placeholder_transcript: true`

When enabled, compacted native segments are shown as a single visible
placeholder message and are expanded back into native compaction artifacts on
future requests.

The bundle also exposes a session action that toggles this view mode:

- `Collapse compacted messages`
- `Expand compacted messages`

The toggle appears only after the session contains compacted history. It
changes the visible projection only. Retained native history stays canonical
and is rebuilt using the updated session override.

By default, native compaction follows the same effective auth mode as normal
Responses requests, and the selected mode selects the upstream compaction
protocol (API-key uses the dedicated compact endpoint; ChatGPT uses remote
compaction v2 over the normal Responses endpoint). See the
[native compaction specification](docs/development/specifications/native-compaction/index.md)
for the full protocol, retained-history, and compatibility contract.

Set `use_chatgpt_auth_for_compaction: false` to force a ChatGPT-authenticated
session to use the API-key mode and its dedicated compact endpoint. This
requires `config.api_key` or `OPENAI_API_KEY`.

By default, compaction uses the same `model` as normal requests. Set
`compaction_model` to use a different model for the compaction API call, for
example:

```json
{
  "model": "gpt-5.5",
  "compaction_model": "gpt-5.4-mini"
}
```

The compacted native output shape is model-dependent. Both visible-message and
opaque-artifact shapes are valid as long as future requests continue from the
compacted native history.

Maintainers can find the complete protocol, compatibility, lifecycle, and
verification contract in the
[native compaction specification](docs/development/specifications/native-compaction/index.md).

The action no longer accepts a freeform `instructions` field. When the backend
requires top-level instructions, native compaction uses the same config-driven
system-message pipeline as normal requests:

- enable `system_message_as_instructions: true`
- set `system_message` as usual
- enable `strip_leading_system_or_developer_message: true` if older sessions
  still contain a persisted leading `system` or `developer` message

When `system_message_as_instructions: false`, native compaction follows the
same request-time message-injection path as a normal request. See the
[native compaction technical specification](docs/development/specifications/native-compaction/technical-spec.md)
for the input boundary, metadata stripping, and `compaction_summary` handling
details.

### Prompt caching session action

It exposes a session action with id `regenerate_prompt_cache_key` that replaces
the current session-owned prompt cache key without changing the visible
transcript. Its UI element uses the `session_settings` placement and anchors
the button after `prompt_cache_key`, so frontends supporting settings actions
do not also place it in the ordinary session-action bar.

## Capabilities and caveats

- API-key mode supports both non-streaming and streaming Responses requests.
- ChatGPT mode is streaming-only in the current implementation. Non-streaming
  requests fail with a clear error.
- The provider retains Responses-native history (including reasoning items
  with `encrypted_content`) so future turns can replay native items rather
  than flattening everything to plain chat text. This retained native history
  is what makes `reasoning.context: "all_turns"` effective on follow-up turns.
- Reasoning requests include `reasoning.encrypted_content` so raw reasoning can
  be preserved even when the model does not expose readable reasoning text.
- ChatGPT-backed requests use `store: false`; the system prompt stays a leading
  `system`/`developer` message in `input` (see
  [System prompt placement for ChatGPT mode](#system-prompt-placement-for-chatgpt-mode)).
- Flex processing and prompt-cache retention are automatically disabled when
  the ChatGPT endpoint is selected.
- Native compaction is intentionally different from human-readable summary
  insertion. It preserves provider-native compacted artifacts for future
  Responses requests instead of replacing history with a plain assistant
  summary. See the
  [native compaction specification](docs/development/specifications/native-compaction/index.md)
  for the protocol, compatibility, and lifecycle contract.
- OpenAI Responses currently exposes automatic compaction and reasoning
  retention, but not an independent provider-native tool-use-clearing policy.

## Bundle layout

The bundle splits responsibilities across its provider and extensions
(transport, attachments, tools, reasoning, usage, verbosity, prompt caching,
ChatGPT auth, and native compaction). See
[Bundle layout](docs/development/bundle-layout.md) for the responsibility split
and the implementation classes registered by the bundle.

## Troubleshooting

- Authentication errors:
  check `OPENAI_API_KEY` in the repo root `.env`, set `api_key` in config, or
  verify the saved ChatGPT credential file exists when using `chatgpt` / `auto`.
- ChatGPT mode says streaming is required:
  use the streaming request path, or switch `auth_mode` to `api` / `auto`.
- ChatGPT requests behave oddly on older sessions:
  enable `system_message_as_instructions: true` and
  `strip_leading_system_or_developer_message: true`.
- Reasoning controls do nothing:
  make sure `plugins.request_options_feature.RequestOptionsFeature` is loaded.
- Verbosity control does not appear or has no effect:
  check whether the catalog explicitly disables verbosity for this model or
  `show_verbosity_ui` is false.
- Tool calls never appear:
  load at least one tool plugin and use a model/prompt that will actually call
  tools.
- Native compaction action is missing:
  make sure the active provider is `openai_responses` and the bundle was loaded
  from `path:/absolute/path/to/plugins/openai_responses` or equivalent.
- Native compaction reports `Missing required parameter: 'input[...].status'`:
  older plugin versions removed required `status` and `id` fields from native
  web-search history. Update the plugin and retry compaction; existing stored
  web-search items retain these fields.

## Tests

For contributors and local validation:

Run the fast default package suite:

```bash
pytest plugins/openai_responses/tests -q
```

This package defaults to `-m 'not integration and not saved_credentials'`.

Run local (non-hosted) integration tests, including the application-level
endpoint tests that exercise this plugin through `AgentApplication`:

```bash
pytest plugins/openai_responses/tests -m 'integration and not api and not slow_integration and not saved_credentials' -q
```

Run hosted API integration tests:

```bash
pytest plugins/openai_responses/tests -m 'integration and api and not slow_integration and openai' -q
```

Tests carrying `provider_integration` directly exercise provider/extension
classes without `AgentApplication`. The iOS bundle runner positively selects
that marker and supplies the embedded requests-transport configuration from a
prebuilt ZIP; ordinary source runs retain the package's normal SDK defaults.

Run manual ChatGPT-auth integration tests separately:

```bash
pytest plugins/openai_responses/tests -m 'saved_credentials' -q
```

The OpenAI Responses test suite bootstraps the repo root `.env` during local
use in this repo and does not overwrite already-exported environment variables.
Hosted API tests typically require `OPENAI_API_KEY`. Manual integration tests
also require saved ChatGPT auth state.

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
