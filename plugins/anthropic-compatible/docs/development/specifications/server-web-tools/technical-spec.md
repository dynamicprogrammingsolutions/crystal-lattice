# Anthropic server web-tools technical specification

## Extensions and capability gates

The package registers:

```text
AnthropicWebSearchExtension
  requires provider:anthropic + supports_anthropic_server_web_search

AnthropicWebFetchExtension
  requires provider:anthropic + supports_anthropic_server_web_fetch
```

The provider emits those optional support tags only for explicit true values:

```json
{
  "capabilities": {
    "anthropic_server_web_search": true,
    "anthropic_server_web_fetch": true
  }
}
```

Absent or false capabilities disable the extension, its UI, and automatic
request fields. No support is inferred from a base URL, model ID, or
authentication mode. Explicit raw request options retain the baseline
provider's final-override behavior.

## Configuration and request mapping

Search uses `web_search_20250305`:

| Setting | Request field |
|---|---|
| `enable_anthropic_server_web_search` | Adds/removes the server descriptor |
| `anthropic_server_web_search_allowed_domains` | `allowed_domains` |
| `anthropic_server_web_search_blocked_domains` | `blocked_domains` |
| `anthropic_server_web_search_max_uses` | `max_uses` |
| `anthropic_server_web_search_location_country` | `user_location.country` |
| `anthropic_server_web_search_location_city` | `user_location.city` |
| `anthropic_server_web_search_location_region` | `user_location.region` |
| `anthropic_server_web_search_location_timezone` | `user_location.timezone` |

Fetch uses `web_fetch_20250910`:

| Setting | Request field |
|---|---|
| `enable_anthropic_server_web_fetch` | Adds/removes the server descriptor |
| `anthropic_server_web_fetch_allowed_domains` | `allowed_domains` |
| `anthropic_server_web_fetch_blocked_domains` | `blocked_domains` |
| `anthropic_server_web_fetch_max_uses` | `max_uses` |
| `anthropic_server_web_fetch_max_content_tokens` | `max_content_tokens` |
| `anthropic_server_web_fetch_citations` | `citations.enabled` |

Both enable settings default false. Fetch citations default true once fetch is
enabled. Optional values are omitted unless configured.

Domain values accept arrays and ordinary comma/newline-separated UI input,
then trim, lowercase, and deduplicate entries. Allowed and blocked lists are
mutually exclusive for each tool. Use limits and fetch content tokens must be
positive integers.

## Supported control matrix

The configuration exposes only fields supported by the selected basic
versions:

| Control | Search | Fetch |
|---|---|---|
| Allowed/blocked domains | yes | yes |
| Approximate user location | yes | no |
| Maximum uses | yes | yes |
| Result size | no upstream field | approximate included-text `max_content_tokens` |
| Citation enablement | citations returned without toggle | yes |

`max_uses` limits calls, not result count. The package does not invent a
search result-count/size field. Fetch `max_content_tokens` applies
approximately to included web-page text and does not bound binary/PDF content.
Public metadata bounds are a separate persistence/display safety measure and
do not change provider results.

## Tool composition

The extensions run after `AnthropicToolsExtension` and append their
provider-native descriptors to the Messages `tools` array. Existing local
schemas, including `WebSearch` and `WebFetch`, remain unchanged. A matching
provider server-tool name/version family is not appended twice.

Server calls never populate `metadata.tool_calls`, produce core `tool`
messages, or trigger application tool execution. Raw request options run after
the extensions and may replace the complete `tools` request field.

## Streaming and native history

The provider reducer:

- preserves `server_tool_use`, `web_search_tool_result`, and
  `web_fetch_tool_result` blocks in content order;
- reconstructs partial server-tool input JSON;
- appends each `citations_delta.citation` to the indexed text block;
- preserves unknown additive fields and opaque provider continuation values.

The complete returned blocks remain in canonical native history and are sent
back unchanged on later turns. Fetched document bodies and encrypted search
payloads may therefore exist in provider-native session history when required
for continuation. They are never copied into public message metadata.

## Public metadata

The extensions project:

- `metadata.server_tool_events`: non-executable started/completed/failed
  summaries with provider, tool, tool-use ID, bounded query/URL input,
  source count, retrieved URL/time, and documented error code;
- `metadata.url_citations`: existing cross-provider citation links;
- `metadata.web_search_sources`: existing cross-provider consulted sources;
- `metadata.anthropic_server_web_usage`: reported search/fetch request counts;
- `metadata.server_tool_metadata_truncation`: omitted-entry and
  truncated-field counts.

Limits per assistant message:

| Data | Limit |
|---|---:|
| Server-tool events | 32 |
| Search sources | 32 |
| URL citations | 64 |
| URL | 4,096 characters |
| Title/tool-use ID/retrieval time | 512 characters |
| Query/cited text/snippet | 1,024 characters |

Entries preserve first-seen order and are deduplicated by stable semantic
identity. Metadata excludes retrieved bodies, PDF/base64 data,
`encrypted_content`, `encrypted_index`, arbitrary caller objects, unknown
input fields, and credentials.

## Client-tool coexistence

The server toggles are independent from the client settings:

```text
enable_anthropic_server_web_search
enable_anthropic_server_web_fetch
web_search_enabled
web_fetch_enabled
```

Server-only, client-only, neither, and explicitly both are valid. The client
tools retain class IDs `claude_web_search_tool` and `claude_web_fetch_tool`
and model-facing names `WebSearch` and `WebFetch`; server names are
`web_search` and `web_fetch`.

## Compatibility and verification

Official Anthropic configuration advertises both optional capabilities while
leaving enablement false. Compatible endpoints such as Ollama advertise
neither and therefore receive no automatic server descriptors or UI.

Deterministic verification covers request matrices, validation, raw override
precedence, stream reduction, errors, bounds, non-execution, session reload,
and exact native replay. A descriptor-loaded application test crosses plugin
discovery, local HTTP transport, application events, persistence, and reload.
A real Ollama test proves unsupported-feature omission.

Hosted API-key search/fetch tests are maintained as a separate gated
verification step and are not evidence until explicitly run. Saved-OAuth
acceptance remains outside this refinement.