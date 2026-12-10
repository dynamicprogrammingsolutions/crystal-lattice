# Anthropic Server Web Search, Web Fetch, And Citations

Add opt-in Anthropic server-side web search and web fetch while preserving the
existing client-side Claude tools as explicit alternatives.

## Requirements checklist

### Functional requirements

- [x] `AnthropicWebSearchExtension` can enable and configure the supported
  Anthropic server web-search tool.
- [x] `AnthropicWebFetchExtension` can enable and configure the supported
  Anthropic server web-fetch tool.
- [x] Search and fetch request controls include supported domain, location,
  usage-limit, result-size, and citation options.
- [x] Streamed server-tool events, results, citations, and sources are mapped
  into stable core metadata and display contracts.
- [x] Provider-native web-tool history remains reusable on later turns.
- [x] Users can explicitly select Anthropic server web tools, existing
  `claude-tools` web tools, or neither.
- [x] Configuration and documentation consistently distinguish
  `Anthropic server web search` from the existing client-side Claude-compatible
  web search backed by Gemini or Tavily.
- [x] Server-tool request shaping is independent of whether the provider
  receives an API key or a saved OAuth credential; final OAuth-plus-search
  acceptance is owned by subtask 030.

### Non-functional requirements

- [x] Enabling server web tools never silently removes, renames, or duplicates
  the existing `ClaudeWebSearchTool` or `ClaudeWebFetchTool`.
- [x] URL, citation, source, and retrieved-content metadata are bounded and
  safe for persistence and display.
- [x] Provider feature configuration, UI, enablement, and public metadata live
  in the extensions.
- [x] Compatible endpoints that do not support server web tools omit the
  request fields and present no misleading UI.

Parent Task:
`tasks/20260824-direct-claude-provider-and-plugin-login/000-main.md`

Depends On:

- `tasks/20260824-direct-claude-provider-and-plugin-login/010-direct-claude-provider-runtime.md`

Specification:

- `plugins/anthropic-compatible/docs/development/specifications/anthropic-provider/index.md`

## Supporting facts

- The repository already has client-side Claude-compatible web search and web
  fetch tools backed by configurable local integrations.
- The shipped `claude-anthropic` agent currently enables the client-side
  `claude-tools` web search with a Gemini or Tavily backend. That capability is
  not Anthropic's provider-native server web search.
- Anthropic server tools use provider-native content blocks and citation/source
  metadata rather than the ordinary client tool-result loop.
- Local Ollama does not provide these Anthropic server tools.
- The completed provider already preserves unknown Anthropic content blocks in
  canonical native history, but its streaming reducer does not yet append
  `citations_delta` values to text blocks and no extension projects
  `server_tool_use`, `web_search_tool_result`, or `web_fetch_tool_result`
  blocks into public metadata.
- The currently installed Anthropic SDK exposes request shapes for
  `web_search_20250305` and `web_fetch_20250910`. Together they cover allowed
  and blocked domains, approximate search location, per-request use limits,
  fetch content-token limits, and fetch citation enablement.
- Current official Anthropic documentation lists
  `web_search_20260318` and `web_fetch_20260318` as the current versions while
  retaining support for the basic `web_search_20250305` and
  `web_fetch_20250910` versions. The newer family adds behavior for dynamic
  filtering/server-tool callers and, in the `20260318` versions,
  `response_inclusion` control for nested server-tool results.
- Anthropic exposes no basic web-search result-count or result-size request
  field. The supported request-side result-size control is web fetch's
  approximate text `max_content_tokens`; it does not bound binary content such
  as PDFs. Public metadata truncation limits are a separate
  persistence/display safety contract, not a provider search-result control.
- Cross-branch task review reserves package requirement `ANTH-021` for
  subtask 020, so this server-web-tools refinement must use `ANTH-022`.
- The existing cross-provider display contract renders
  `metadata.url_citations` and `metadata.web_search_sources` in the terminal
  and mobile client. The macOS message renderer does not currently render
  those fields; native cross-entrypoint acceptance remains owned by subtask
  030.
- `ClaudeWebSearchTool` and `ClaudeWebFetchTool` expose the client-side tool
  names `WebSearch` and `WebFetch`. Anthropic's server tool descriptors use
  `web_search` and `web_fetch`, so independently enabling both paths does not
  create duplicate provider tool names.
- The existing client search has a `web_search_enabled` setting and compact
  control. Client fetch honors `web_fetch_enabled` but does not currently
  declare that setting in its schema or UI, so explicit client/server/neither
  selection is incomplete for fetch.
- Canonical provider-native web result blocks may contain encrypted or
  retrieved document content needed for a later provider turn. That native
  content cannot be truncated without breaking the history-reuse requirement;
  the boundedness requirement therefore applies to public/display metadata and
  prohibits copying retrieved bodies or encrypted payloads into that metadata.

## Execution plan

Status: Approved

Deliver this as an opt-in refinement of the completed Anthropic provider. The
provider will continue to own generic content-block streaming and canonical
native history. Two capability-gated extensions will separately own search and
fetch configuration, UI, request descriptors, response projection, and public
metadata. Small pure helpers may be shared by those extensions for domain
normalization, bounds, event/result pairing, and citation/source projection.

The server extensions will append provider-native tool descriptors to the same
Messages `tools` array that may already contain client-executed tool schemas.
They will never expose server calls through `metadata.tool_calls`, because that
would incorrectly send them through the local application tool loop.
`RequestOptionsFeature` will retain final override precedence.

The public configuration contract proposed for approval is:

| Capability/setting | Default | Anthropic request mapping |
|---|---:|---|
| `capabilities.anthropic_server_web_search` | absent/false | Emits the search extension's required tag and UI only when true |
| `enable_anthropic_server_web_search` | `false` | Adds one `web_search_20250305` descriptor when true |
| `anthropic_server_web_search_allowed_domains` | omitted | `allowed_domains` |
| `anthropic_server_web_search_blocked_domains` | omitted | `blocked_domains` |
| `anthropic_server_web_search_max_uses` | omitted | `max_uses` |
| `anthropic_server_web_search_location_country` | omitted | `user_location.country` |
| `anthropic_server_web_search_location_city` | omitted | `user_location.city` |
| `anthropic_server_web_search_location_region` | omitted | `user_location.region` |
| `anthropic_server_web_search_location_timezone` | omitted | `user_location.timezone` |
| `capabilities.anthropic_server_web_fetch` | absent/false | Emits the fetch extension's required tag and UI only when true |
| `enable_anthropic_server_web_fetch` | `false` | Adds one `web_fetch_20250910` descriptor when true |
| `anthropic_server_web_fetch_allowed_domains` | omitted | `allowed_domains` |
| `anthropic_server_web_fetch_blocked_domains` | omitted | `blocked_domains` |
| `anthropic_server_web_fetch_max_uses` | omitted | `max_uses` |
| `anthropic_server_web_fetch_max_content_tokens` | omitted | `max_content_tokens` |
| `anthropic_server_web_fetch_citations` | `true` | `citations.enabled` |

The requirement for supported domain, location, usage-limit, result-size, and
citation controls is interpreted against the upstream fields actually
available for each basic tool:

| Control family | Search baseline | Fetch baseline |
|---|---|---|
| Domain filtering | allowed or blocked domains | allowed or blocked domains |
| Approximate location | country, city, region, timezone | not supported |
| Usage limit | `max_uses` | `max_uses` |
| Result size | no upstream request field | `max_content_tokens` for included text |
| Citations | returned search citations; no enable toggle | `citations.enabled` |

The implementation will not invent an
`anthropic_server_web_search_max_results` setting or mislabel `max_uses` as a
result-size limit. It will document that fetch `max_content_tokens` is
approximate, applies to included web-page text, and does not limit fetched
binary/PDF content. The separate public metadata bounds below protect session
persistence and rendering after the provider response; they do not alter the
provider's search or fetch result set.

Both descriptors use their fixed provider names, `web_search` and `web_fetch`.
The extension normalizers will accept schema-native arrays for domain lists
and comma/newline-separated values from ordinary text UI controls, trim and
deduplicate them in first-seen order, and send only non-empty optional fields.
Allowed and blocked domains are mutually exclusive per tool. Supplying both,
or a non-positive use/content limit, will produce an actionable pre-transport
configuration error instead of applying undocumented precedence.

Server and client tools remain independent:

- `enable_anthropic_server_web_search` and
  `enable_anthropic_server_web_fetch` control provider-executed Anthropic
  tools;
- the existing `web_search_enabled` and `web_fetch_enabled` settings control
  `ClaudeWebSearchTool` and `ClaudeWebFetchTool`;
- all four may be false, either family may be selected, and deliberately
  enabling both families is allowed because their tool identities and
  execution locations are distinct;
- the bundled `claude-anthropic` profile keeps its existing Gemini/Tavily
  client tools enabled and leaves both server tools disabled by default.

The official Anthropic provider configuration will advertise both optional
capabilities so the server controls are available. Anthropic-compatible
profiles, including Ollama, will not advertise them unless the endpoint owner
explicitly opts in. An absent capability therefore removes the extension,
its UI, and automatic request shaping; raw `request_options` remains an
endpoint-validated escape hatch under the baseline provider contract.

Response projection will retain the complete provider block sequence in native
history and add bounded public metadata to the final core assistant message:

- `url_citations`: existing cross-provider link entries derived from text
  citations, with fetch-result URLs associated where the provider citation
  location does not itself contain a URL;
- `web_search_sources`: existing cross-provider source entries derived from
  `web_search_result` blocks, excluding `encrypted_content`;
- `server_tool_events`: ordered safe summaries of `server_tool_use`, result,
  and error blocks with `provider: "anthropic"`, tool-use ID, tool name,
  lifecycle phase, a bounded `query` or `url` input preview, source count,
  retrieved URL/time where applicable, and documented provider error code;
- `anthropic_server_web_usage`: reported `web_search_requests` and
  `web_fetch_requests` counts from Anthropic usage.

`server_tool_events` is a display-only lifecycle contract, not an executable
tool-call contract. The extensions will emit chunk-local started/completed/
failed summaries on streaming partials and the ordered bounded summary on the
final message. They will also contribute generic message-footer declarations
for non-zero search/fetch counts. Existing terminal/mobile citation and source
renderers will consume the two established link-list fields; focused renderer
tests will lock that behavior. Subtask 030 retains ownership of real
OAuth-to-search rendering and post-reload acceptance across mobile and
desktop.

Public projection uses shared named limits, initially 32 server-tool events,
32 sources, and 64 citations per assistant message; 4,096 characters per URL,
512 per title, and 1,024 per query, cited-text, or snippet field. Projection
preserves first-seen order, deduplicates sources by URL and citations by their
URL/location identity, and records truncation counts rather than silently
claiming completeness. It never copies retrieved document bodies, PDF/base64
data, encrypted search payloads, authorization values, or arbitrary native
caller objects into public metadata. Complete native blocks remain canonical
and are persisted only for provider continuation.

### Checkpoint 1: specification and stable contracts

1. Add a focused package refinement under
   `plugins/anthropic-compatible/docs/development/specifications/server-web-tools/`
   with an index, technical contract, and requirements/evidence table.
   Specify:
   - the exact configuration and capability keys above;
   - the basic-versus-current tool version matrix, the reason the two basic
     descriptor versions are pinned, and the newer behaviors deliberately
     excluded;
   - the per-tool control matrix, including the absence of a search result-size
     field and the exact limits of fetch `max_content_tokens`;
   - extension/provider ownership and extension ordering;
   - client/server selection semantics;
   - request validation and raw-request-option precedence;
   - streamed and non-streamed native block handling;
   - the public metadata shapes and exact bounds;
   - persistence, replay, compatible-endpoint, redaction, and hosted-test
     expectations.
2. Link the refinement from the package specification and development index.
   Add an `ANTH-022` umbrella row to the package requirements table while
   keeping the detailed server-web-tool requirements in the refinement.
3. Refine the portable provider specification and public provider-authoring
   guidance with an optional `metadata.server_tool_events` display contract.
   Add one portable requirement for bounded, non-executable server-tool
   lifecycle summaries while leaving each provider package responsible for
   wire-specific extraction and native continuation history.
4. Confirm before implementation that the official API still supports the
   pinned basic versions and that their controls match the matrix above.
   Record `20260318` as the current documented version without silently
   upgrading this task. Stop for review if the basic versions have been
   removed, require a new beta/security boundary, or make search/fetch
   availability credential-specific in a way that conflicts with this task.

Checkpoint evidence: specification links resolve, requirement IDs cover every
task requirement without overlapping document/PDF citations or advanced
server tools, and the configuration/metadata examples are internally
consistent.

### Checkpoint 2: capability gates, request shaping, and explicit selection

1. Add `AnthropicWebSearchExtension` and `AnthropicWebFetchExtension` to the
   package exports and plugin descriptor. Give each its own provider and
   capability required tags, schema, distinct Anthropic-server label, ordinary
   UI controls, namespaced state, and request initializer.
2. Extend `AnthropicProvider.get_tags` only with the two explicit optional
   capability-to-tag mappings. Do not infer server-tool support from a model
   name, auth mode, or official-looking base URL.
3. Merge each enabled server descriptor into the existing request `tools`
   array after `AnthropicToolsExtension` has converted local schemas. Detect
   the exact matching server descriptor type/name so repeated hooks do not
   duplicate it; do not remove or rewrite `WebSearch`, `WebFetch`, or any
   unrelated tool.
4. Add pure normalization and validation helpers for domain lists, approximate
   location, positive limits, and descriptor construction. Keep auth fields
   out of this state so API-key and later saved-OAuth configurations produce
   identical server-tool request bodies.
5. Make `ClaudeWebFetchTool` declare its existing `web_fetch_enabled` setting
   and an explicit client-side control. Clarify the existing search/fetch
   labels and descriptions as client-side Gemini/Tavily/local tools without
   changing class IDs, tool names, schemas, execution behavior, or defaults.
6. Advertise both server capabilities in the official Anthropic provider
   configuration and leave the server enablement toggles false. Keep the
   bundled direct agent's existing client settings intact. Update deterministic
   default-config assertions to prove the four independent controls and
   distinct labels.

Checkpoint evidence: isolated extension tests assert every request field,
validation case, merge order, duplicate prevention, absent-capability
behavior, absence of an invented search result-size field,
API-key/OAuth-config invariance, and raw request override precedence. They
also prove that normalized basic descriptors do not add dynamic-filtering
callers, deferred loading, cache bypass, or `response_inclusion`. A
default-config application test proves server-only, client-only, neither, and
deliberately-both resolution without changing the existing client tool
identities.

### Checkpoint 3: streamed native blocks, metadata, and history reuse

1. Teach the generic Anthropic content-block reducer to append
   `citations_delta.citation` values to the indexed text block. Preserve
   chunk-local text behavior and all unknown deltas.
2. Add shared, pure server-web response helpers used by both extensions to:
   - pair `server_tool_use` blocks with search/fetch result blocks by
     `tool_use_id`;
   - distinguish success from documented provider result errors;
   - extract search source links and fetch retrieval identity;
   - associate text citations with search or fetched-document sources without
     changing provider-native citation indices;
   - normalize usage counts;
   - apply the specified bounds, deduplication, truncation counts, and field
     allowlists.
3. Project chunk-local `server_tool_events` during streaming and complete
   metadata during final/native-to-core conversion. Never add server calls to
   `metadata.tool_calls`, synthesize application tool-result messages, or
   trigger an extra local tool-loop generation.
4. Verify both ordinary and streaming responses. Preserve complete
   `server_tool_use`, `web_search_tool_result`, `web_fetch_tool_result`, text
   citation, encrypted continuation, and fetched document blocks in native
   history. Reload a serialized session and assert that the next request sends
   those blocks back unchanged.
5. Extend usage/public-footer behavior with the two reported server request
   counts while preserving existing token/cache/compaction accounting.

Checkpoint evidence: deterministic Core tests cover interleaved text,
thinking, local tool calls, both server web tools, citation deltas, multiple
results, provider result errors, malformed additive fields, metadata bounds,
session serialization/reload, and a follow-up request. Tests explicitly prove
that no server tool is offered to or executed by the application tool loop.

### Checkpoint 4: application path, compatibility, and displays

1. Add an application-loaded integration fixture using the real plugin
   descriptor, `AgentApplication`, session persistence, and a local fake
   Anthropic HTTP/SSE endpoint. Assert the outgoing request and the returned
   core/session data through the public application event stream rather than
   calling extension hooks directly.
2. Exercise both client and server tool families in that fixture. Prove that
   changing the server toggles changes only provider descriptors, changing
   client toggles changes only local schemas, and disabling all four emits
   neither family.
3. Add terminal rendering coverage for bounded server activity, citations, and
   sources in ordinary history and final stream events. Retain the existing
   `url_citations` and `web_search_sources` display shapes.
4. Add focused mobile component coverage for the existing citation/source
   contract if the new Anthropic metadata exposes an uncovered shape. Do not
   add Anthropic protocol logic to a frontend. Desktop native rendering and
   the combined saved-OAuth flow remain subtask 030 acceptance unless a
   backend contract defect prevents that task.
5. Add a real Ollama compatibility check with both extensions installed but
   both capability tags absent. It must complete a baseline request, expose no
   server-web UI, and send no server descriptors. An explicitly opted-in fake
   compatible profile separately proves that capability configuration, rather
   than URL/model inference, controls availability.

Checkpoint evidence: the public application/HTTP-facing event path preserves
server-tool metadata and reload history; current terminal/mobile renderers
show bounded links; and an enabled local Ollama test confirms clean omission.

### Checkpoint 5: hosted Anthropic acceptance and reconciliation

1. Add selective hosted tests marked `integration`, `api`, and `anthropic`:
   - streamed search with a narrow prompt, at least one
     `server_tool_use`/`web_search_tool_result`, reported search usage, a
     source-attributed final, and persisted native history;
   - fetch of an explicit public URL already present in user context, with
     citations enabled, a fetch result, reported fetch usage, and bounded
     public metadata;
   - a post-reload follow-up that reuses the provider-native blocks and
     completes without replaying them through the client tool loop.
2. Keep API-key hosted acceptance in this task. Add deterministic proof that
   request shaping is auth-agnostic, but do not implement or simulate saved
   OAuth acquisition. Subtask 030 owns the real saved-OAuth-plus-search
   acceptance after subtask 020 supplies credentials.
3. Run the focused fast, application, client-tool, renderer, local Ollama, and
   hosted suites listed below. Reconcile the server-web refinement and parent
   requirements with exact evidence only after the relevant command collects
   and passes.
4. Stop for user review if hosted behavior requires undocumented credential
   extraction, a private client identity, a different persistence/security
   boundary, or an unapproved replacement of the existing client tools.

### Implementation decisions and open questions

- Proposed decision: use separate `AnthropicWebSearchExtension` and
  `AnthropicWebFetchExtension` classes with shared pure normalization and
  projection helpers. Approval of this plan approves those ownership
  boundaries.
- Proposed decision: use the exact Anthropic-prefixed configuration keys in
  the table above. Do not add a single server/client mode key that would couple
  the provider package to `claude-tools`.
- Proposed decision: pin the baseline to `web_search_20250305` and
  `web_fetch_20250910` even though current official documentation lists the
  `20260318` versions. The basic versions remain supported and cover every
  approved direct-call control without coupling this task to server-side code
  execution, dynamic filtering, tool-search/deferred-loading callers, fetch
  cache bypass, or nested-result elision. The newer dynamic-filtering path and
  `response_inclusion` semantics require coordinated code-execution/history
  decisions and belong to subtask 016 or a separately approved refinement.
- Proposed decision: satisfy the result-size requirement only through the
  upstream-supported fetch `max_content_tokens` field. Basic search has no
  result-count/size field; do not invent one, treat `max_uses` as result size,
  or confuse display-metadata truncation with request shaping.
- Proposed decision: server search and fetch are independently opt-in and
  default false. Existing client search/fetch defaults stay unchanged.
- Proposed decision: server-only, client-only, neither, and explicitly both
  are valid. The UI must name execution location/backing service clearly.
- Proposed decision: official Anthropic support is an explicit provider
  capability; compatible endpoints receive no server fields or controls
  unless explicitly opted in.
- Proposed decision: allowed and blocked domain lists are mutually exclusive,
  invalid limits fail before transport, and no implicit precedence or
  clamping is introduced.
- Proposed decision: fetch citations default on once fetch itself is enabled;
  users may explicitly disable them.
- Proposed decision: complete provider-native blocks remain lossless for
  continuation. Only public/display metadata is bounded, and it excludes
  retrieved bodies and encrypted payloads.
- Proposed decision: server activity uses `metadata.server_tool_events` and
  never `metadata.tool_calls`; citations and sources reuse the established
  `url_citations` and `web_search_sources` contracts.
- Proposed decision: authentication chooses provider credentials but does not
  branch request shaping or response normalization.
- Open requirement questions: none. Approval of this Draft is required before
  the proposed public configuration, validation, and metadata contracts are
  implemented.

### Documentation

- Add the package-owned server-web-tools specification refinement and
  requirements first, then keep its evidence current through delivery.
- Add `plugins/anthropic-compatible/docs/server-web-tools.md` for package users
  and link it from the package README. Cover installation, capability opt-in,
  all settings, distinct server/client labels, domain-list validation,
  location semantics, the basic/current tool-version matrix, the deliberate
  basic-version scope, per-request use limits, fetch-only text result sizing,
  citations, persisted native history, costs/usage counts, supported
  models/endpoints, and safe troubleshooting.
- Update the Anthropic provider implementation map and parent specification to
  describe the two extensions and the generic reducer's limited transport
  role.
- Update the portable provider specification, its requirements, and the
  provider implementation standard with the optional bounded,
  non-executable `server_tool_events` contract. Do not make server tools a
  mandatory capability for providers.
- Update `plugins/claude-tools/README.md` so `WebSearch`/`WebFetch` are clearly
  documented as client-executed alternatives backed by Gemini, Tavily, or the
  local fetch path, with independent credentials and billing.
- Update current default-agent documentation only to describe behavior that
  ships: client tools remain the default and Anthropic server tools are
  available as explicit toggles. Do not publish target-only claims before
  implementation.
- Run documentation preparation and the MkDocs build from maintained sources;
  never edit `docs_site/prepared/` or `docs_site/dist/`.

### Task checklist

- [x] Complete Checkpoint 1 specification, requirements, and API-version
  confirmation.
- [x] Record `ANTH-022` ownership and the basic/current version and supported
  control matrices.
- [x] Define the optional portable `server_tool_events` display contract and
  evidence boundary.
- [x] Add search/fetch capability tags, extension registration, schemas, and
  distinct UI.
- [x] Implement validated search and fetch descriptor composition without
  disturbing local tools or raw request precedence.
- [x] Complete explicit client/server/neither selection, including the missing
  client fetch schema/UI declaration and default-config evidence.
- [x] Extend citation-delta reduction and implement bounded server-event,
  citation, source, fetch, error, and usage projection.
- [x] Prove ordinary/streaming native-history persistence, reload, and
  follow-up reuse without application tool-loop execution.
- [x] Add the real descriptor-loaded `AgentApplication`/HTTP fixture and
  renderer coverage.
- [x] Add and run the enabled Ollama omission test.
- [x] Run selective hosted Anthropic search, fetch, and post-reload follow-up
  tests with API-key auth.
- [x] Run focused regressions, formatting, lint, type checking, docs
  preparation, and site build.
- [x] Publish current package/client-tool documentation and reconcile
  requirement evidence.
- [x] Record completion evidence and leave saved-OAuth cross-entrypoint
  acceptance to subtask 030.

### Requirement verification

- Search enablement and controls: extension unit tests assert the exact
  `web_search_20250305` descriptor for enablement, domains, location, and
  `max_uses`, assert that no unsupported result-size setting or field is
  exposed, and prove that no newer dynamic-filtering/response-inclusion fields
  are added; the hosted streamed-search test proves the official public API
  still executes the supported basic version.
- Fetch enablement and controls: extension unit tests assert the exact
  `web_fetch_20250910` descriptor for domains, `max_uses`,
  fetch-only `max_content_tokens`, and citation enablement, including the
  documented text-only/approximate sizing semantics; the hosted fetch test
  proves the official public API still executes the supported basic version.
- Supported control coverage: specification and schema assertions map domains
  to both tools, location to search, usage limits to both tools, result sizing
  only to fetch, and citation enablement to fetch. They separately assert that
  metadata truncation bounds do not change request descriptors or claim to
  limit provider results.
- Streamed events, results, citations, sources, and safe bounds: deterministic
  streaming fixtures traverse the real provider reducer and extensions, then
  assert `server_tool_events`, `url_citations`, `web_search_sources`, usage
  counts, order/deduplication/truncation, and absence of encrypted or retrieved
  body data. Terminal/mobile renderer tests prove the maintained display
  contract.
- Provider-native history reuse: a Core/session serialization test and the
  application-loaded local HTTP/SSE test issue a follow-up request and assert
  exact native server blocks and citation arrays on the second wire request.
  The hosted post-reload follow-up is the decisive real-provider check.
- Explicit server/client/neither selection and preservation of existing tools:
  the default-config application test exercises all four selection states and
  asserts unchanged `claude_web_search_tool`, `claude_web_fetch_tool`,
  `WebSearch`, and `WebFetch` identities plus non-duplicated server
  descriptors.
- Distinct configuration/documentation: descriptor-loaded UI assertions prove
  unambiguous Anthropic-server and Gemini/Tavily/local-client labels; reviewed
  package and client-tool pages document separate execution, credentials, and
  billing.
- Credential independence: deterministic request tests compare configs that
  differ only in API-key versus injected OAuth-mode credential fields and
  require identical tool descriptors and normalized response metadata. Real
  saved-OAuth acceptance remains requirement evidence for subtask 030, not
  this task.
- Unsupported compatible endpoints: capability-resolution/UI tests and the
  enabled real Ollama test prove absent extensions, no misleading controls,
  no server descriptors, and an otherwise successful baseline request.

### Additional implementation verification

- Run the fast package suite:
  `pytest plugins/anthropic-compatible/tests -q`.
- Run focused client-tool regressions:
  `pytest plugins/claude-tools/tests/test_claude_web_search_tool.py
  plugins/claude-tools/tests/test_claude_web_fetch_tool.py -q`.
- Run the focused application/default-config/server-rendering tests, then
  `pytest application/python/tests -q` if the focused slice passes.
- Run the enabled local compatibility slice with its marker, including the new
  server-tool omission case:
  `pytest plugins/anthropic-compatible/tests -m
  "integration and ollama and not api and not slow_integration" -q`.
- Run hosted API tests explicitly with
  `integration and api and anthropic`; run search and fetch tests selectively
  to control cost. Assert the emitted basic descriptor versions in the
  captured/request evidence. A credential-gated skip is reported as not run.
- If mobile metadata rendering changes, run its focused Jest test and
  TypeScript check. Subtask 030 owns native OAuth/search checkpoints and
  desktop cross-entrypoint acceptance.
- Run package Black, Ruff, and Pyright checks for touched Python source/tests,
  `git diff --check`, documentation preparation, and the MkDocs build.
- Verify citation order/location identity before and after streaming,
  serialization, and reload; verify source/event truncation counters at every
  configured bound.
- Verify native history retains the provider-required fetched/encrypted blocks
  while public/session message metadata contains no retrieved body, base64/PDF
  data, encrypted payload, credential, or unbounded arbitrary input.
- Verify server result errors are visible as bounded event status/error codes
  and do not become local tool errors or trigger retries outside the
  provider's existing retry policy.

## Implementation Notes

### 2026-10-22 deterministic and local delivery

Implemented:

- `AnthropicWebSearchExtension` using supported basic
  `web_search_20250305` descriptors and
  `AnthropicWebFetchExtension` using supported basic
  `web_fetch_20250910` descriptors;
- explicit optional capability tags, official-provider defaults, distinct
  server controls, independent client controls, request validation, duplicate
  prevention, and raw request-option precedence;
- fetch-only approximate text result sizing through `max_content_tokens`,
  with no invented search result-count/size setting;
- generic citation-delta accumulation plus bounded `server_tool_events`,
  `url_citations`, `web_search_sources`, usage, truncation, and result-error
  metadata;
- complete provider-native server-tool/result/citation persistence and exact
  post-reload replay without exposing server calls as executable
  `metadata.tool_calls`;
- explicit client `WebSearch`/`WebFetch` labels and a newly declared
  `web_fetch_enabled` schema/UI control without changing client tool IDs,
  names, schemas, execution, or defaults;
- terminal server-activity/citation/source rendering and a focused mobile
  citation/source component test;
- package, portable-provider, provider-authoring, default-config, and
  client-tool documentation, including `ANTH-022` and `PPI-018`;
- two hosted API-key test definitions for later approved execution.

Local verification:

- `pytest plugins/anthropic-compatible/tests -q` with the current worktree
  first on `PYTHONPATH`: 98 passed, 29 deselected; the focused server-web
  unit/stack slice passed 26 tests.
- Descriptor-loaded local HTTP `AgentApplication` integration: 1 passed,
  covering plugin discovery, server-only selection, response metadata,
  persistence, reload, and native follow-up replay.
- `pytest plugins/claude-tools/tests -q`: 159 passed, 9 deselected.
- Focused default-config, Claude system-message, and terminal-rendering
  application tests: 24 passed, 4 deselected.
- Enabled local Ollama non-API/non-slow slice: 12 passed, 115 deselected,
  including unsupported server-web capability/UI/request omission.
- Focused Pyright over changed Anthropic source/tests: 0 errors.
- Ruff over changed Python packages/tests and `git diff --check`: passed.
- Documentation preparation and MkDocs build: passed with existing
  navigation/link warnings.
- Hosted API-key tests were collected explicitly (2 tests) but not executed.

Blocked or incomplete verification:

- The mobile `MessageBubble` Jest test could not run because the mobile
  workspace dependencies are absent and `jest` is unavailable. No frontend
  production behavior changed; the test covers the existing
  `url_citations`/`web_search_sources` renderer with Anthropic-normalized
  metadata.
- The broad application suite was interrupted after 8 minutes while blocked
  in a subprocess-oriented test: 106 tests had passed, 122 were deselected,
  and no failure had occurred. The directly affected focused application tests
  passed.
- Hosted Anthropic search/fetch and post-reload calls were not made because
  the user withheld approval for external API-key tests. ASWT-007 and final
  task completion remain open.
- Saved-OAuth cross-entrypoint acceptance remains owned by subtask 030.

### 2026-11-12 hosted API-key acceptance

- The selective hosted server-search test passed against the official
  Anthropic API. It verified streamed server-tool activity, source and citation
  projection, reported search usage, provider-native search-result retention,
  session serialization/reload, and a successful real-provider follow-up.
- The selective hosted server-fetch test passed against the official
  Anthropic API. It verified fetched-page citations, reported fetch usage,
  provider-native fetch-result retention, and exclusion of continuation bodies
  from public metadata.
- Both tests used the repository-root `ANTHROPIC_API_KEY`; no credential value
  was printed or copied. Saved-OAuth cross-entrypoint acceptance remains owned
  by subtask 030.

## Completion Notes

- Outcome: Anthropic server web search and fetch are implemented, documented,
  and accepted with API-key authentication against the official hosted API.
- Decisive hosted evidence:
  - `test_hosted_basic_server_search_streams_citations_and_reuses_history`:
    1 passed in 9.30 seconds.
  - `test_hosted_basic_server_fetch_returns_citations_and_usage`: 1 passed in
    3.96 seconds.
- Requirement evidence: hosted search, hosted fetch, citations/sources, usage,
  native persistence, and post-reload continuation are complete. Deterministic
  and local evidence recorded above continues to cover configuration,
  boundedness, compatible-endpoint omission, and explicit client/server tool
  selection.
- Deferred ownership: saved Anthropic OAuth cross-entrypoint search and
  continuation acceptance remains in
  `tasks/20260824-direct-claude-provider-and-plugin-login/030-claude-client-and-terminal-integration.md`.
