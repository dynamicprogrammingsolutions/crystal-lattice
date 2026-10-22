# Anthropic server web tools

This refinement defines opt-in Anthropic server-side web search and web fetch
for the `anthropic` provider package.

It covers:

- separate search and fetch extensions;
- explicit optional capability gates;
- basic direct-call request descriptors and supported controls;
- provider-native server-tool blocks, citations, sources, and usage;
- bounded public metadata and lossless native continuation history;
- coexistence with the client-executed Claude-compatible `WebSearch` and
  `WebFetch` tools;
- compatible-endpoint omission and local/hosted verification boundaries.

Current implementation status and evidence are tracked in
[Requirements](requirements.md). The wire, configuration, metadata, and
version boundaries are defined in the [Technical specification](technical-spec.md).

This refinement extends the
[Anthropic-compatible provider specification](../anthropic-provider/index.md)
and the optional server-tool contract in the
[portable provider implementation specification](../../../../../../docs/development/specifications/portable-provider-implementation/index.md).

## Version scope

The extensions deliberately emit the supported basic direct-call versions:

- `web_search_20250305`;
- `web_fetch_20250910`.

Current Anthropic documentation lists `web_search_20260318` and
`web_fetch_20260318`. The basic versions remain supported and provide the
approved domain, search-location, usage-limit, fetch text-size, and fetch
citation controls without coupling this feature to server-side code execution,
dynamic filtering, deferred tool loading, fetch cache bypass, or nested-result
`response_inclusion`.

Dynamic-filtering and `response_inclusion` behavior requires coordinated
code-execution and native-history decisions. It remains outside this
refinement and is owned by the advanced server-tools work.

## Implementation boundary

`AnthropicWebSearchExtension` and `AnthropicWebFetchExtension` own public
configuration, UI, capability gating, request shaping, response projection,
tests, and user documentation. The provider owns only generic content-block
reduction and lossless native history. The application tool loop never
executes Anthropic server calls.

OAuth acquisition is outside this refinement. Request shaping and response
normalization do not branch on credential mode; the final saved-OAuth search
acceptance belongs to the client/terminal integration task.