# Anthropic provider implementation

## Runtime classes

- `anthropic_plugins.provider.AnthropicProvider`
- `anthropic_plugins.tools_extension.AnthropicToolsExtension`
- `anthropic_plugins.reasoning_extension.AnthropicReasoningExtension`
- `anthropic_plugins.reasoning_controls_extension.AnthropicReasoningControlsExtension`
- `anthropic_plugins.context_editing_extension.AnthropicContextEditingExtension`
- `anthropic_plugins.compaction_extension.AnthropicCompactionExtension`
- `anthropic_plugins.usage_extension.AnthropicUsageExtension`
- `anthropic_plugins.prompt_caching_extension.AnthropicPromptCachingExtension`
- `anthropic_plugins.web_search_extension.AnthropicWebSearchExtension`
- `anthropic_plugins.web_fetch_extension.AnthropicWebFetchExtension`

All extension classes plus the provider are registered by
`agent_plugin.json`.

## Provider boundary

`AnthropicProvider` owns:

- Anthropic SDK client construction;
- mutually exclusive API-key or private runtime OAuth bearer consumption;
- model discovery;
- ordinary and streaming transport;
- generic ordered content-block accumulation;
- plain text conversion;
- native history;
- request cancellation;
- provider-owned SDK retry configuration;
- safe generic request failures.

`AnthropicOAuthFeature` in `anthropic-auth-app` owns credential-path matching,
mode selection, validation, preflight refresh, and the private refresh
adapter. `AnthropicProvider` consumes the resulting private runtime object,
performs one pre-output 401 refresh/rebuild/retry, and never persists it.

Effective OAuth mode additionally owns the compatibility mechanics that must
be applied at the provider boundary: the Claude Code `x-app` header, required
OAuth betas, the fixed identity system block, and known-tool canonicalization.
Those mechanics are absent from API-key and compatible-endpoint requests.

The optional `user_agent` provider setting controls `User-Agent` in both auth
modes and takes precedence over that header in `headers`. Without an explicit
value, the provider suppresses the SDK and underlying HTTP-client defaults.
The requests transport also suppresses requests/urllib3 defaults. No Claude
Code version is hardcoded.

The provider's content-block reducer preserves text, thinking,
redacted-thinking, tool-use, and unknown block data. Preserving native data
does not make the provider the owner of the corresponding public feature.

The provider declares the existing request-only `request.messages` channel.
At serialization it translates that current native channel into Anthropic
Messages and top-level system content, including feature-rendered instructions.
Stored native history keeps its templates; raw payload options cannot replace
the current message/system channel.

## Extension boundaries

`AnthropicToolsExtension` owns tool schema conversion, call/result projection,
partial input JSON, and Anthropic tool interop.

`AnthropicReasoningExtension` owns streamed reasoning, redacted thinking,
signatures, reasoning metadata, and native-history reconstruction. It
contributes no request config or UI.

`AnthropicReasoningControlsExtension` normalizes official model capability
data, supplies known Claude regex fallbacks, contributes model-specific UI,
and maps normalized settings into `thinking` and `output_config`.
`RequestOptionsFeature` remains the final raw request override.

`AnthropicContextEditingExtension` owns thinking retention, tool-use clearing,
their independent capability gate, request composition, beta requirement, UI,
and applied-edit metadata.

`AnthropicCompactionExtension` owns automatic compaction enablement, trigger,
instructions, model-capability gate, request composition, beta requirement,
and safe public compaction metadata. The complete compaction block remains in
native history.

`AnthropicUsageExtension` owns public token metadata, formatting, turn/session
accumulation, stable turn IDs and terminal/tool-call state, and the standard
cumulative fields consumed by performance extensions. It treats reported
iteration usage as authoritative and exposes separate compaction token classes.

`AnthropicPromptCachingExtension` owns automatic top-level cache configuration,
enabled/TTL UI, and capability gating. Cache usage remains in
`AnthropicUsageExtension`.

`AnthropicWebSearchExtension` and `AnthropicWebFetchExtension` own optional
server-web capabilities, distinct configuration/UI, basic versioned
descriptors, bounded events/citations/sources/usage metadata, and
client/server labeling. Shared pure helpers pair native result blocks and
enforce public metadata bounds. Complete native server-tool blocks remain
provider history and never become executable core `tool_calls`.

Extensions use shared provider state but keep feature state under namespaced
keys:

```text
anthropic_runtime
anthropic_tools
anthropic_usage
anthropic_server_web_search
anthropic_server_web_fetch
```

## Streaming sequence

1. The provider initializes a minimal Messages payload.
2. Tools, context editing, compaction, reasoning controls, and caching add
   their request fields and beta requirements; generic request options run
   last.
3. The SDK yields events normalized to plain dictionaries.
4. The provider updates a lossless ordered assistant block accumulator.
5. Extensions project tool calls, reasoning partials, compaction/edit status,
   and usage.
6. The provider appends one completed native assistant message.
7. Extensions finalize public metadata.
8. Core persists the full provider-native history.

## Verification layout

- `test_provider_unit.py`: transport/config/model/conversion/reducer contracts.
- `test_extensions_unit.py`: isolated extension ownership and mapping.
- `test_stack_integration.py`: deterministic Core stack and persistence.
- `test_ollama_integration.py`: real local Messages transport and application
  loading, model discovery, effort passthrough, usage, and Duration/TPS.
- `test_ollama_reasoning_effort_integration.py`: slow local Granite low/high
  reasoning-size effectiveness.
- `test_anthropic_api_integration.py`: minimal official API verification.
- `test_anthropic_oauth_user_agent_api_integration.py`: explicitly gated saved
  OAuth login, discovery, and ordinary/streaming Opus 5.5 acceptance with a
  configured or omitted user-agent, plus old-version rejection through both
  transports.
- `test_anthropic_stage3_api_integration.py`: official capability descriptors,
  prompt caching, adaptive interleaving, authentication errors, and
  cancellation.
- `test_context_management_unit.py`: context-management config, UI, tags,
  request ordering, beta validation, block/delta reduction, metadata, and
  iteration usage.
- `test_anthropic_compaction_api_integration.py`: slow official streaming
  compaction, persistence, replay, and follow-up continuation.
- `test_server_web_tools_unit.py`: request matrices, validation, stream
  reduction, projection, bounds, and auth independence.
- `test_server_web_tools_application_integration.py`: real descriptor loading,
  local HTTP transport, application events, persistence, reload, and replay.

The deterministic tests define exact behavior. Ollama tests prove real
compatible transport. Hosted tests cover only official API behavior that the
local endpoint cannot establish.