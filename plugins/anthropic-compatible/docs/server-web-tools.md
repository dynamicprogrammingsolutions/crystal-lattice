# Anthropic server web tools

The Anthropic-compatible package can add Anthropic-hosted web search and web
fetch to direct Anthropic Messages requests.

These are provider-native server tools. Anthropic executes them inside the
request and returns server-tool blocks, sources, and citations. They are
separate from Crystal Lattice's client-executed Claude-compatible `WebSearch`
and `WebFetch` tools.

## Enable the capabilities

Compatible endpoints do not all support Anthropic server tools. Make support
explicit on the official provider configuration:

```json
{
  "providers": {
    "anthropic_api": {
      "provider": "anthropic",
      "api_key": "${env:ANTHROPIC_API_KEY}",
      "base_url": "https://api.anthropic.com",
      "model": "claude-sonnet-5",
      "capabilities": {
        "anthropic_server_web_search": true,
        "anthropic_server_web_fetch": true
      }
    }
  }
}
```

This makes the settings available but does not send either tool. Both enable
settings default to false.

Ollama and other compatible endpoints should omit these capability flags
unless they implement the corresponding Anthropic protocol.

## Enable search or fetch

Server search:

```json
{
  "enable_anthropic_server_web_search": true,
  "anthropic_server_web_search_max_uses": 3,
  "anthropic_server_web_search_allowed_domains": [
    "docs.python.org",
    "peps.python.org"
  ],
  "anthropic_server_web_search_location_country": "US",
  "anthropic_server_web_search_location_timezone": "America/New_York"
}
```

Server fetch:

```json
{
  "enable_anthropic_server_web_fetch": true,
  "anthropic_server_web_fetch_max_uses": 2,
  "anthropic_server_web_fetch_max_content_tokens": 4096,
  "anthropic_server_web_fetch_allowed_domains": [
    "example.com"
  ],
  "anthropic_server_web_fetch_citations": true
}
```

Allowed and blocked domains cannot be configured together for the same tool.
Domain lists may be arrays or comma/newline-separated values from an ordinary
text UI.

Use limits and fetch content-token limits must be positive integers.

## Supported controls

| Control | Server search | Server fetch |
|---|---|---|
| Allowed or blocked domains | yes | yes |
| Approximate country/city/region/timezone | yes | no |
| Maximum uses per request | yes | yes |
| Result-size control | no upstream field | `max_content_tokens` |
| Citation enablement | citations returned without a toggle | yes |

`max_uses` limits how many times the tool can run; it does not limit result
count. Anthropic does not expose a result-count or result-size field for the
basic search tool, so this package does not add one.

Fetch `max_content_tokens` is an approximate limit on web-page text included
in context. It does not limit binary content such as PDFs.

## Basic and current tool versions

This package emits:

- `web_search_20250305`;
- `web_fetch_20250910`.

Anthropic currently documents `web_search_20260318` and
`web_fetch_20260318` as the current versions while continuing to support the
basic versions.

The basic versions are intentional: they provide direct search/fetch and all
controls documented above without enabling the newer dynamic-filtering,
server-side code-execution/caller, deferred-loading, cache-bypass, or
`response_inclusion` behavior. Those features require additional execution
and native-history policy and are outside this package feature.

Advanced callers can use raw `request_options` as the final protocol escape
hatch, but doing so replaces normalized extension request fields and remains
endpoint-validated.

## Choose server tools, client tools, or neither

The controls are independent:

| Execution location | Search setting | Fetch setting |
|---|---|---|
| Anthropic server | `enable_anthropic_server_web_search` | `enable_anthropic_server_web_fetch` |
| Crystal Lattice client | `web_search_enabled` | `web_fetch_enabled` |

The client `WebSearch` tool uses Gemini or Tavily credentials and billing. The
client `WebFetch` tool retrieves and processes content from the Crystal Lattice
runtime. Anthropic server tools use the direct Anthropic request and its
credential/billing.

Server-only, client-only, neither, and deliberately both are valid. The
bundled `claude-anthropic` agent keeps its existing client tools enabled and
leaves server tools disabled until selected.

## Results, citations, and history

Messages expose:

- source links under `metadata.web_search_sources`;
- citation links under `metadata.url_citations`;
- non-executable lifecycle summaries under `metadata.server_tool_events`;
- reported search/fetch request counts under
  `metadata.anthropic_server_web_usage`.

Public metadata is bounded for persistence and display. It excludes fetched
document bodies, PDF/base64 data, encrypted provider payloads, arbitrary
caller data, and credentials.

The complete provider-native server-tool blocks remain in the session's
native history because Anthropic may require them on a follow-up turn. Public
metadata bounds do not truncate that canonical continuation history and do
not change the provider's result set.

## Authentication and compatible endpoints

Server-tool request shaping does not depend on whether the provider receives
an API key or a saved OAuth credential. Credential acquisition and refresh are
owned by the authentication plugin.

If a compatible endpoint lacks the explicit capability, no server-web
settings or automatic request descriptors are shown. Raw request options can
still be sent deliberately and will surface the endpoint's normal sanitized
request error if unsupported.

## Cost and troubleshooting

Anthropic may bill server-tool uses separately from model tokens. Inspect the
reported server-web usage counts and current Anthropic pricing before enabling
the feature.

Common failures:

- `max_uses_exceeded`: increase the matching maximum-use setting or reduce the
  requested work;
- `url_not_allowed`: check fetch allowed/blocked domains and ensure the URL is
  present in the conversation where required;
- `too_many_requests` or `unavailable`: retry according to the provider's
  normal error/retry policy;
- no controls visible: enable the matching provider capability;
- no tool sent: enable the matching server-tool setting;
- wrong execution location: check the independent server and client toggles.