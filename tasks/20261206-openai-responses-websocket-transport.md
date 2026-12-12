# OpenAI Responses WebSocket transport with response continuation

Add a `websocket` transport to the `openai_responses` provider that speaks the ChatGPT Codex
endpoint's `response.create` WebSocket protocol (the transport Codex uses), with
`previous_response_id` continuation, so HTTP-only clients stop losing the prompt cache on
gpt-5.6/6.x models. Everything new is opt-in in this delivery; changing defaults is a
separate decision.

## Requirements checklist

- [x] R1 WebSocket transport: with `transport = "websocket"` the `openai_responses` provider sends
      `response.create` frames over a pooled WebSocket to the ChatGPT Codex endpoint
      (`wss://chatgpt.com/backend-api/codex/responses`) and yields the same `response.*` events as
      the HTTP path, so usage journal, prompt-cache accounting, request debug log and the tool
      loop are unchanged.
- [x] R2 Response continuation (`previous_response_id`; later requests of a session carry only the
      new items; stored history is not trimmed): works over the WebSocket transport and on the
      public API (API-key mode over HTTP), opt-in through the existing `enable_previous_response_id`
      key. A rejected continuation (`previous_response_not_found`) retries once with the full
      history. Changing the defaults to Codex behaviour (on for `websocket`, on for API-key
      HTTP) is deferred to a separate decision once proven (see "Deferred").
- [x] R3 The WebSocket transport works with and without tools (tools as the `additional_tools`
      input item, function-call items in continuation). When it is selected there is no automatic
      fallback to HTTP; failures surface as request errors.
- [x] R4 Client-identity headers/metadata on the socket (`originator`, User-Agent, `OpenAI-Beta`,
      `session_id`/`conversation_id`/`x-client-request-id`, `client_metadata` and the
      "responses lite" marker) are configurable. Only what the transport needs is sent by
      default; if the backend refuses the socket without Codex identity headers, the
      Codex-equivalent becomes the default. The probe records whether each option changes
      acceptance or cache behaviour.
- [x] R5 Connection lifecycle: connections are pooled per (base URL, account, session/prompt
      cache key) in the application runtime store (`context["runtime_store"]`), one in-flight
      request per connection, idle reaping, reconnect on drop or on the server's 60-minute
      connection cap, reconnect with a refreshed token, closed on application shutdown.
- [x] R6 Proof: benchmark variants over the WebSocket transport (`gpt-6.2-sol`, `gpt-5.6-sol`,
      with and without the `generate: false` warm-up; ≥ 3 repeats) measured in the six-value form
      and served-vs-expected, compared with the HTTP path and the Codex control run. Success is
      a served share at the Codex control level (≈ 99 %) for `gpt-6.2-sol`, where HTTP serves 7 %.
      → Met. 1k initial prefix (3 × 20 rounds, `runs/ws`): gpt-5.6-sol 67 % → 99 %; gpt-6.2-sol
      11 % → 83 % (misses only while the prefix is below ≈4–5.5k plus ≈10 % later rounds). 10k
      initial prefix (3 × 12 rounds, `runs/ws-10k`, no errors): gpt-6.2-sol HTTP 0 % → socket with
      continuation **99 %** (36 of 36 rounds served, waste share 3.6 %, input cost $0.26 vs
      $1.66) — the control level.
- [x] R7 Opt-in first: every new behaviour is enabled only through explicit config keys; with
      none set, the provider behaves exactly as today. The affected config keys are reported to
      the user with the first delivery.

## Decisions (approved 2026-12-06)

1. Client identity on the socket: configurable, default not sent; try the options and record
   whether they make a difference. If the backend refuses the socket without Codex identity
   headers, make the Codex-equivalent the default.
2. Continuation: Codex behaviour becomes the default after it is proven to work; also for the
   public API (API-key mode).
3. No fallback to HTTP; the WebSocket transport must work with tools and without tools.
4. Dependency: the official OpenAI SDK supports the transport (`client.websocket_connect(...)`,
   `openai[realtime]` extra → `websockets`) — use it instead of a hand-rolled client where its
   typed API suffices; drop to the underlying `websockets.sync` connection only where it does not.
5. First delivery is entirely opt-in so current behaviour is unchanged and the benchmark can
   use the feature through config keys; changing defaults is a separate decision/confirmation
   (see "Deferred"). The user wants to see the affected config keys.

## Deferred (separate decision/confirmation)

- ~~Flip the continuation defaults~~ → decided 2026-12-06 (see "Default change" below): ChatGPT
  auth defaults to the WebSocket with continuation on; API-key defaults unchanged; warm-up stays
  off. Implemented in the working tree, uncommitted, awaiting the user's commit confirmation.
- Any default change for the identity headers beyond what R4 mandates (not needed: identity is
  not required by either endpoint).

## Supporting details

### Facts: Codex's WebSocket protocol (codex-rs `dba4920b86`, trace of 0.174.0)

- URL: base URL with `https→wss` + `/responses` (`codex-client/src/provider.rs:99`).
- Handshake headers (`core/src/client.rs:1725-1760`): `Authorization`, `chatgpt-account-id`,
  `OpenAI-Beta: responses_websockets=2026-02-06`, `originator`, `x-client-request-id` (thread id),
  session headers (`session_id`, `conversation_id` = thread id), compatibility headers, optional
  `x-codex-routing-hint` (service-tier based), optional `x-oai-attestation` (host integrations
  only — not required by default).
- Single request frame `{"type":"response.create", …}` (`codex-api/src/common.rs:467-534`):
  HTTP body fields plus `generate` and `client_metadata`. Per-request "headers" travel in
  `client_metadata` (`ws_request_header_x_openai_internal_codex_responses_lite: "true"`,
  `x-codex-turn-state`, `session_id`, `thread_id`, `turn_id`,
  `x-codex-ws-stream-request-start-ms`). Server→client messages are the same `response.*`
  events as SSE.
- Warm-up = `response.create` with `generate: false` (`responses_websocket.rs:560`): the prefix
  is ingested, nothing is generated, its id is the first real request's `previous_response_id`
  (Codex's first turn: 13,696 of 17,333 tokens cached).
- Error handling: `previous_response_not_found` → retry the full request;
  `websocket_connection_limit_reached` → reconnect (60-minute connection limit). Routing
  affinity: the handshake's load-balancer cookies (`__oailb`, `__cflb`) are pinned per
  connection (`http-client/src/chatgpt_routing_affinity.rs`).
- `x-codex-turn-state`: captured from a response and echoed only within the same turn (new
  `OnceLock` per turn, `core/src/client.rs:2053`); not a cross-request cache lever.
- Items carry ids and `internal_chat_message_metadata_passthrough`; tools are an
  `additional_tools` input item. Unknown whether ids/metadata are mandatory → probe.
- Codex control smoke: gpt-6.2-sol served ≈ 99 % of expected cached tokens vs 0–7 % over HTTP.

### Facts: HTTP path findings (2026-12-06)

- The ChatGPT endpoint rejects `previous_response_id` over HTTP:
  `400 {"detail": "Unsupported parameter: previous_response_id"}` (continuation is
  WebSocket-only). `reasoning.context = "all_turns"` changes nothing for gpt-6.2-sol.
- HTTP responses carry `x-codex-turn-state`, `x-models-etag`, `x-codex-*` plan/limit headers; no
  load-balancer cookies are set.
- The provider's existing `openai_responses_previous_response` extension (uncommitted) already
  derives the continuation point from the last assistant message's `response_id` metadata and
  trims the request-only channel; it is ignored with ChatGPT auth on HTTP.

### Facts: OpenAI SDK (2.46.0 in the dev env, 2.32.0 in the CLI venv; plugin requires ≥ 2.46)

- `client.websocket_connect(extra_headers=…)` returns a session that connects lazily via
  `websockets.sync.client.connect(url, user_agent_header=…, additional_headers={auth headers,
  extra_headers})`; URL = `client.websocket_base_url` (or base URL with ws scheme) + `/responses`.
  `websockets` is needed (`openai[realtime]` extra); 16.0 is installed in the CLI venv.
- `session.send({...})` emits `{"type": "response.create", **params}`; `previous_response_id` is
  a typed param, `client_metadata`/`generate` are not (pass through the untyped dict or the raw
  connection). Reconnection helpers: `ReconnectingEvent`, `ReconnectingOverrides`,
  `is_recoverable_close`.

### Facts: Crystal Lattice hook points

- `stream_api` is the provider's own hook (`core/python/agent_core/plugin/provider.py:414-433`
  delegates to `self.plugin.stream_api(native_messages, working_state, request_id=…)`); extensions
  cannot replace it → the transport dispatch lives in `OpenAIResponsesProvider`.
- `initialize_request(native_messages, state, *, context)` receives `context`;
  `context["runtime_store"]` / `context["tool_runtime"]` is the application-owned
  `RuntimeStore` (`core/python/agent_app/application_future.py:224`: `get`, `get_or_create`,
  `set`, `pop(close=True)`, `clear`; closes values via `aclose`/`close`), provided by
  `ApplicationContext` (`core/python/agent_app/app_context.py`). Plugins are short-lived
  per request; the pool must live there.

### Assumptions (to verify in Phase 0)

- The socket accepts requests without ids on items, without `client_metadata` and without the
  Codex `originator`/User-Agent (the HTTP endpoint does).
- The ChatGPT token stays valid for the connection lifetime or a 401 close can be retried with a
  refreshed token.
- On the public API, `previous_response_id` chaining works with `store: false` for the default
  data-retention policy.

### Constraints carried over

- Benchmark uses its own login under `prompt-cache-lab/benchmark/auth/` (never the daily
  `~/.crystal/auth/chatgpt-auth.json`). Do not push `develop`. Crystal Lattice commits only on
  request. Do not restore the revoked-certificate Codex 0.113.0 binary.

## Implementation Notes

### Phase 0 probe results (2026-12-06, `prompt-cache-lab/tmp/ws-probe/probe.py`, SDK `client.responses.connect` + `send_raw`/`recv_bytes`)

- Minimal accepted handshake: `Authorization` + `chatgpt-account-id`. `OpenAI-Beta` is not
  required; no `originator`/User-Agent/`session_id` headers needed (identity not required → R4
  default stays "not sent").
- Minimal accepted frame: public-API item format (no item ids, no `client_metadata`):
  `{"type":"response.create", model, stream: true, input, store: false, include,
  reasoning, prompt_cache_key, text, tool_choice, parallel_tool_calls, tools}`; public
  `tools` function format works; `function_call_output` items continue a tool call.
- Continuation: `previous_response_id` + **new items only** → cached 3,968 of a ~4,038-token
  prefix (≈98 %) on later rounds; without continuation on the same connection → 0. Misses still
  occur occasionally (1 of ~8 later rounds; consistently the first tool continuation right after
  a session's first request). Echoing `x-codex-turn-state` via `client_metadata` changes nothing.
- Full history + `previous_response_id` is accepted but billed as full input (8,100 → 12,181
  tokens) → do not send full history.
- Warm-up `generate: false` accepted (6 events, `status: completed`, 0 output, ~0.5 s); the
  first real request is then cached (3,968).
- The "responses lite" marker (`client_metadata.ws_request_header_x_openai_internal_codex_responses_lite
  = "true"`) is rejected unless `reasoning.context = "all_turns"` (error `invalid_request_error`,
  param `reasoning.context`); it is not needed.
- Continuation state is **bound to the connection**: `previous_response_id` on a new connection →
  `400 "Invalid previous_response_id."` → after a reconnect resend the full history.
- Server events: standard `response.*` plus `codex.rate_limits`, `codex.response.metadata`
  (response headers incl. `x-codex-turn-state`), `response.metadata`,
  `responsesapi.websocket_timing`; errors arrive as `{"type":"error","error":{...},"status":400}`.
  Unknown event types must be ignored by the consumer.
- One transient drop observed (`ConnectionClosedError: no close frame received or sent`, ~18 s
  after a tool continuation) → reconnect + retry required.
- SDK: `client.responses.connect(extra_headers=…).enter()` works on 2.32.0 and 2.46.0;
  `websocket_base_url` honoured; `send_raw`/`recv_bytes` give full frame control.

### Phase 1 implementation (2026-12-06, Crystal Lattice, uncommitted)

- New `plugins/openai_responses/src/openai_responses_plugins/openai_responses_websocket.py`:
  `ResponsesWebSocketError` (`status_code` for the 401 recovery), `websocket_responses_url`,
  `normalize_event` (flattens nested `error` frames), `is_previous_response_error`,
  `ResponsesWebSocketConnection` (lazy `websockets.sync` socket, one in-flight request per
  lock, `recv(timeout=request timeout)`, `last_response_id`, closes on failure/abandon),
  `ResponsesWebSocketPool` (one connection per session key, idle reaping, `drop`/`close`),
  `pool_from_context` (app `runtime_store` via `get_or_create`; process-wide fallback without a store).
- Provider (`openai_responses_provider.py`): `provider_transport = "websocket"` (requires ChatGPT
  auth, else `ValueError`), `stream_api` dispatch, shared `_handle_event` for all three event
  loops (HTTP behaviour unchanged; 674 plugin unit tests pass), `_stream_websocket_request`
  (continuation chaining when the pooled connection produced the session's last output,
  full-history retry on `Invalid previous_response_id`, warm-up `generate: false` with
  failure tolerance, 401 → ChatGPT auth recovery once, rate limits from
  `codex.response.metadata`), config helpers, schema entries. Request debug log: `transport`
  on response records plus `connection`/`warmup`/`retry` transport events.
- `continuation_point` (previous-response extension) now also anchors on `function_call`
  output items so tool-call turns chain; applies to API-key HTTP too.
- Config keys (all opt-in; defaults unchanged): `provider_transport` (`websocket` value),
  `enable_previous_response_id` (existing key, now effective on the WebSocket transport),
  `websocket_warmup`, `websocket_extra_headers`, `websocket_client_metadata`,
  `websocket_idle_timeout_ms`. Dependency added: `websockets>=13.0`.
- Tests: `tests/openai_responses_websocket_fake.py` (in-process fake Codex socket),
  `test_openai_responses_websocket_unit.py` (17), `test_openai_responses_provider_websocket_unit.py`
  (16: frame/handshake shape, chaining, full-history retry, connection-bound state, idle
  reaping, warm-up success/failure, tool round-trip, no HTTP fallback, drop → error,
  drop + recovery, auth validation, defaults unchanged, opt-in headers/metadata, 401 recovery),
  extension tests (+2). Live smoke through the real provider: 3 turns, turns 2–3 chained
  (`continuation: true`, `input_items: 1`).


### Phase 2 results (2026-12-06, `prompt-cache-lab/runs/ws`, run `ws-20261206T092540Z-127ae5`)

| variant | served share (all) | served share (rounds ≥ 4) | waste share | input cost |
|---|---|---|---|---|
| gpt-6.2-sol (HTTP) | 11 % | 11 % | 85 % | $1.73 |
| gpt-6.2-sol-ws-nochain | 81 % | 82 % | 53 % | $0.54 |
| gpt-6.2-sol-ws | 83 % | 85 % (90 % of rounds hit) | 50 % | $0.50 |
| gpt-6.2-sol-ws-warm | 80 % | 81 % | 54 % | $0.56 |
| gpt-5.6-sol (HTTP) | 67 % | 68 % | 60 % | $1.74 |
| gpt-5.6-sol-ws | 99 % | 99 % (100 % of rounds hit) | 6 % | $0.75 |

- Over HTTP gpt-6.2-sol misses at every prefix size (plan-all: 1 hit in 60 rounds). Over the
  socket it is served once the prefix reaches ≈4–5.5k tokens — with or without continuation — so
  a pinned connection is what makes 6.2 cacheable; the continuation is decisive for 5.6 (67 → 99 %).
- Residual 6.2 misses over the socket: rounds 1–3 (prefixes 1.4k–4.2k) and ≈10 % of later rounds,
  some as partial hits (e.g. 10,880 of 24,761 — a replica holding an older prefix version).
- 9 of 189 socket requests failed with `websocket send failed: ConnectionClosedOK` (server closes
  idle connections; rounds are minutes apart) → led to the reconnect-once-on-stale-socket fix
  (`websocket_reconnect` transport event, full history on the fresh connection). Those 9 are
  excluded from the shares; with the fix they would be full-history misses.
- Warm-up: no measurable effect here (6.2's first-round prefix is below its threshold anyway).

### 10k-prefix follow-up (2026-12-06, `prompt-cache-lab/runs/ws-10k`, run `ws-10k-20261206T123135Z-7b3678`)

User request: "Try with initial prefix of 10K and see if it improves." Same harness, plan derived
from the example with `initial_tokens = 10000`, `rounds = 12`, four gpt-6.2-sol lines, 3 repeats,
156 requests, 0 errors.

| variant | served share | rounds served > 0 | waste share | input cost |
|---|---|---|---|---|
| gpt-6.2-sol (HTTP) | 0 % | 0 / 36 | 85 % | $1.66 |
| gpt-6.2-sol-ws | 99 % | 36 / 36 | 3.6 % | $0.26 |
| gpt-6.2-sol-ws-warm | 96 % | 35 / 36 | 18 % | $0.31 |
| gpt-6.2-sol-ws-nochain | 96 % | 35 / 36 | 20 % | $0.31 |

Conclusion: the 83 % was a prefix-size effect of the benchmark design (1k initial prefix below
6.2's caching threshold), not a client limitation. With a 10k prefix the socket + continuation
serves 99 % on every round; HTTP serves nothing at any prefix size. R6 met.
- Public API (step 11): `tests/test_openai_responses_previous_response_api.py` (gated
  `integration`+`api`+`openai`) proves API-key HTTP continuation: second turn carries
  `previous_response_id` and only the new item; `store` keeps its default. Note: continuation is
  a streaming-path feature (`send_request_stream`); the non-streaming `send_request` uses `call_api`.
- Live socket test (step 8): `tests/test_openai_responses_websocket_saved_credentials.py` (gated
  `api`+`saved_credentials`) — 4 turns over one connection, turns 2–4 chained, cache hits ≥ 2 of 3.

### Public API compatibility and the warm-up (2026-12-06, follow-up)

- User decisions: the primary variation is `websocket + enable_previous_response_id +
  websocket_warmup`; test the public API with gpt-6.2-sol as well.
- Public API: `wss://api.openai.com/v1/responses` speaks the same `response.create` protocol
  with an API key (no beta header). Probe: frames, `previous_response_id` continuation and
  `generate: false` accepted; gpt-6.2-sol served 4,035 of 4,038 on continuation turns, and even
  without continuation on the same socket (round 2: 4,035). Provider restriction lifted:
  `provider_transport = "websocket"` now accepts API-key auth (streaming only; `call_api`
  refuses it). Tests: unit (API-key handshake, auto auth, streaming-only) + gated live
  `tests/test_openai_responses_websocket_api.py` (gpt-6.2-sol, 3 chained turns, cache hits) +
  gated HTTP continuation proof with gpt-5-mini earlier. Plugin README updated.
- Warm-up: `generate: false` prefill does not populate the cache on either backend — the
  request right after it is never served (immediately, after 4–10 s, 4k or 13k prefix), and a
  throwaway generating warm-up does not help either (six probe runs; the earlier single hit was
  6.2's randomness). Served traffic comes from continuation off a real response and from the
  prefix cache on a pinned connection. `websocket_warmup` stays opt-in; it costs one
  prefix-sized request per new connection (journaled as a `warmup` transport event, outside the
  six-value tables).
- Benchmark harness (`prompt-cache-lab`): new plan option `system_prefix_tokens` (static system
  message of that size as the `system_message` override, nonce-unique per repeat), new agent
  `benchmark-api` (public API, `${env:OPENAI_API_KEY}`); tests 50 pass.
- Primary-variation run: `runs/primary` — 10k system prefix, 1k first user turn, 10 rounds,
  3 repeats; ChatGPT: HTTP, ws+continuation, ws+continuation+warm-up; public API: HTTP,
  ws+continuation+warm-up. Results (165 requests, 0 errors): ChatGPT HTTP 17 % (5/30 rounds,
  $1.20); ChatGPT ws+continuation 88 % (27/30, $0.37); ChatGPT primary (ws+continuation+warm-up)
  99 % (30/30, waste 3 %, $0.24); public API HTTP **100 %** (30/30, $0.28); public API ws+continuation+warm-up:
  usage reports only new tokens (`input_tokens` ≈ 1.4k, `cached_tokens` 0) so served/expected is
  not computable there ($0.21 per the usage object). The first request is uncached in every
  line; the warm-up's 30/30 vs 27/30 is within noise at three repeats.
- Key finding for the report: gpt-6.2-sol caches perfectly over HTTP on the public API; the
  HTTP caching failure is specific to the ChatGPT (Codex) backend.
- Open: public-API socket continuation billing (usage object shows only new tokens; docs found
  say earlier chain tokens are still billed).

### Default change (2026-12-06, user-approved recommendation)

- ChatGPT auth: `provider_transport` unset → `websocket`; `enable_previous_response_id` unset →
  `true` on the socket (`wire_transport`/`continuation_enabled` in the previous-response
  extension; explicit values win; `provider_transport: "sdk"` is the HTTP escape hatch and the
  parameter is still never sent with ChatGPT auth over HTTP). API-key auth: unchanged (HTTP,
  continuation off). `websocket_warmup` stays `false` (no measured benefit). The session-settings
  checkbox is now offered for ChatGPT auth with the effective default; hidden for ChatGPT over
  HTTP where it cannot work. Unknown `provider_transport` values raise.
- Compatibility pass through the application path with the defaults (no keys set): plain turns
  ✓ (socket, continuation from turn 2 on the reused connection); fast mode ✓ (`service_tier`
  in the frame; backend answers `default` on both transports in this account — pre-existing);
  tools ✓ (`function_call_output` sent as a one-item continuation); native compaction ✓
  (compaction requests still over HTTP via the extension's client; follow-ups continue on the
  socket and were served 3,712–3,968 cached tokens); rate limits ✓ (captured from
  `codex.response.metadata`, journaled); usage journal ✓. Attachments not live-tested (uploads
  stay HTTP; frames carry the same items).
- Tests: 9 existing HTTP-path tests pinned to `provider_transport: "sdk"` (they fake the SDK/HTTP
  client), new default tests; 679 plugin unit tests pass; gated live tests pass (socket with the
  benchmark login; API socket; API HTTP continuation); application suite 679 passed.
- prompt-cache-lab: HTTP plan lines pinned to `provider_transport = "sdk"`; `transport` record
  normalized to `http`/`websocket`; README notes the default.

### Follow-up after real use (2026-12-06): restarts, pauses, Codex parity

- User's own debug log (contexts 330k–670k tokens): every continuation turn on a live
  connection served at 99.9 %; every miss was a request on a NEW connection (`continuation:
  false, reused: false`): app start/restart (3), `terminal_error` drops (2), stale socket (1),
  pauses of 16–39 min (reaped by our 10-min idle default), and short-gap new connections right
  after 660k–676k-token requests (same session, same cache key → closed by the server, a load
  policy; the reconnect path absorbs it).
- Continuation requires the same connection (server rule): a new connection gets `400 Invalid
  previous_response_id` even with Codex's session headers and turn-state. The response id is
  already persisted on the assistant message; nothing client-side can restore the server state.
- Idle experiments (13k prefix, gpt-6.2-sol): 8 min and 20 min idle → the follow-up chained and
  was served (13,184/13,440), with and without 60 s keep-alive pings. Pings are unnecessary; the
  server keeps idle connections 20+ min and caps them at 60 min → default
  `websocket_idle_timeout_ms` raised from 10 min to 60 min (user's choice).
- Codex CLI parity (source + probes): one connection per thread for the process lifetime,
  reused for every follow-up; no keep-alive pings (tungstenite config only enables deflate;
  pings are answered, not sent); on drop → reconnect → `previous_response_not_found` → full
  request retry — the same behaviour. Codex's turn-one cache comes from `prewarm_websocket`,
  a `generate: false` request carrying the ENTIRE first prompt, after which the real first
  request continues with empty input (probe: 13,184/13,418 served). It pays the prefill twice
  (warm-up uncached + cached-priced tokens, ≈ +7 % for that turn, ~1 s slower) — not adopted.
  `prewarm_with_history` on resume: 1 hit, 1 miss in two probes — unreliable, not adopted.
- Fix from the log: tool turns ending in `custom_tool_call` (Codex-style tools) did not chain
  (anchor knew only `message`/`function_call`); the anchor now covers every Responses output
  item type (still served by the live connection's prompt cache, but 692 items instead of 1).
- Committed on request: anchor widening (+test) and the idle-timeout default of 60 min.

### Session routing ids (2026-12-09): the cache survives connections after all

- User hypothesis: Codex's session headers may let a new connection reach the cache. Evidence
  so far only covered the continuation (rejected) and header-less full history (0 %). Probes
  (gpt-6.2-sol, 13k prefix, fresh connection every round, full history, no continuation):
  no headers 0/3 · `originator` only 0/2 · `session_id` 2/2 · `x-client-request-id` 2/2 ·
  `conversation_id` 1/2 · all three 4/4 · full Codex lite form (ids + marker + all_turns)
  1/2. Over HTTP the same ids are only a hint (1/2 each vs 0/2). Codex's control smoke had
  shown 99 % across `exec resume` processes — explained by the session ids (plus its resume
  prewarm), not by a server-side re-attach of the continuation.
- Implemented: `session_routing_headers(session_key)` → deterministic UUIDs (uuid5 of the
  persisted prompt cache key) sent as `session_id`/`conversation_id`/`x-client-request-id`
  on every socket handshake (`chatgpt_session_headers`, default true) and as a hint on
  ChatGPT HTTP requests. No client identity is sent. Live restart simulation (two runtime
  processes, 12.6k prefix): the full-history request after the restart served 12,416/12,630
  (98.3 %) vs ~3,712 before. Tests: handshake ids, cache-key derivation, opt-out, HTTP hint.
- HTTP follow-up (user's curiosity question): with the same full-history-every-request shape
  over plain HTTP, `session_id` alone served 28/30 rounds (93 %) vs 29 % without headers;
  `conversation_id` and `x-client-request-id` alone ≈ baseline (20 %), all three 83 %. So the
  header, not the socket, is what makes gpt-6.2-sol cacheable; the implementation now sends
  only `session_id` (on the socket handshake and on HTTP).
- Remaining: the first request of a brand-new session (nothing cached yet) and prefixes below
  the model's threshold are uncached, as for Codex. The planned Codex patch experiment
  (forced drops) is no longer needed for the mechanism; the 1 h+ cap test remains for the
  cache-lab suite.

### Follow-up: usage, compaction and the continuation invariant (2026-12-11)

- Reported: Codex usage stopped updating after the socket change. Cause: the socket never carries the
  `x-codex-*` rate-limit headers (0 of 80 captured `codex.response.metadata` events had them); the
  limits arrive as `codex.rate_limits` events, which were passed through but never persisted. Fix:
  `parse_rate_limit_event` → the existing snapshot shape; captured on every response with source
  `codex.rate_limits` (state file, request state, usage journal).
- Automatic compaction (`context_management`) over the socket, re-measured with a realistic tool-call
  history: the server compacts the chained context (turn input 90k → 24.9k; a second run 122k → 440
  tokens), turns keep chaining, the compacted context is served afterwards. The earlier "nothing
  shrinks" came from a single retained user message with nothing compactable in it. The trailing
  compaction item (`[C m C]`) only appears when a single user message exceeds the threshold; replaying
  it as input cost the cache for that turn → compaction items are no longer sent as input.
- Manual partial compaction was silently ignored on the socket: the retained suffix kept its old
  response id, the next request chained from it and the server served the pre-compaction context
  (13.5k, uncached). Generalised per the protocol instead of per action: `previous_response_id` is
  only valid while the history up to the response's last output item is what it was when the
  response completed. Every response records a hash-chain digest of "request input + stored output"
  on its output items; `continuation_target` continues only when the current history still has it.
  Any edit before the latest response (delete prefix, modify message, compaction commit, restore)
  → new chain with the full history on the pooled connection; appends and the last user message's
  edit keep chaining; cancelled streams (no digest, socket dropped) are never continued. Applied to
  the HTTP continuation as well; responses without a digest are not continued (one full-history
  request for sessions written before this).
- Tests: unit (+13: rate-limit event parser/capture, no compaction replay, five history mutations →
  new chain, three negative controls, cancel + restart with/without edit, partial output without
  digest, HTTP-path counterparts, digest composition), gated live over gpt-6-luna
  (`test_openai_responses_websocket_history_saved_credentials.py`: deletion, modification, manual
  partial compaction, automatic compaction shrink + chaining, cancel + restart variants). Existing
  gated suites re-run: ChatGPT socket, compaction (3), API-key socket, HTTP continuation (its
  deprecated `gpt-5-mini` default replaced). Real app path with the file store: turn 2 chains.
- Fixture finding: with `system_message_as_instructions` the system prompt is not a session message,
  so visible index 0 is the first user turn.

## Execution plan

Status: Approved (2026-12-06, opt-in first; identity default follows the probe)

### Design

**Components** (all in `plugins/openai_responses`):

1. `openai_responses_websocket.py` (new): connection + pool, no provider knowledge.
   - `ResponsesWebSocketConnection`: wraps one SDK `websocket_connect` session (or the raw
     `websockets.sync` connection when untyped frames are needed). Owns a reader thread that
     pushes parsed events to a queue; answers pings (library default); enforces an idle timeout;
     exposes `stream(frame) -> Iterator[dict]` (one in-flight request at a time, lock), `close()`,
     `age`, `last_used`. Records the handshake response (status, cookies) for reconnects.
   - `ResponsesWebSocketPool`: `connection_for(key, *, headers_factory, url) -> Connection`,
     keyed by `(base_url, account_id, session_key)`; `reap(now)`; `close()`. Installed with
     `runtime_store.get_or_create("openai_responses_websocket_pool", ResponsesWebSocketPool)`.
     Reconnect policy: on `ConnectionClosed`/limit code → drop the connection, retry the request
     once on a fresh connection (full history if the continuation id may have been lost).
2. Provider changes (`openai_responses_provider.py`):
   - Config: `transport` (`http` default | `websocket`), `websocket_warmup` (bool, default
     false), `websocket_client_identity` (bool, default false → sends only what the transport
     needs: auth, `chatgpt-account-id`, `OpenAI-Beta: responses_websockets=2026-02-06`),
     `websocket_client_metadata` (mapping of extra `client_metadata` keys, default empty),
     `websocket_idle_timeout_ms` (default from the SDK/Codex's stream idle timeout).
     Validation: `websocket` requires ChatGPT auth and the default ChatGPT base URL in this
     iteration; invalid → config error at agent build, never a silent HTTP fallback.
   - Request path: `initialize_request` fetches the pool from `context["runtime_store"]` into
     `state`; `stream_api` dispatches by `transport`. The payload built by the unchanged
     pipeline (all extension hooks, including continuation trimming) becomes the frame body;
     `client_metadata`/`generate` are merged in. Events are fed to the existing SSE event
     processing (`process_chunk`-equivalent) so `from_native_messages`, usage journal,
     cache fields and debug logging are shared. Non-streaming callers consume the collected
     stream.
   - Continuation: when `enable_previous_response_id` is on (opt-in), the first
     request of a session sends the full input (or warm-up first), later ones send
     `previous_response_id` + trailing items; `previous_response_not_found` → one full retry.
     Optional warm-up: `generate: false` frame with the static prefix (developer/system items)
     at the first request of a session; its id seeds the continuation; it is journaled as a
     request with zero output so accounting stays honest.
   - Tools: serialize tools as the `additional_tools` item; function calls/outputs as the
     corresponding items in continuation. Verified against the probe's event shapes.
   - Debug log: `transport`, `previous_response_id`, `connection_reused`, `warmup`.
3. API-key mode (public API): continuation via the existing extension semantics over HTTP
   (opt-in; default change deferred). WebSocket transport stays ChatGPT-only unless
   the probe shows a public equivalent.

**Data flow**: messages → existing native-message pipeline → `request` (payload + headers) →
WebSocket dispatch → frame → pool connection → events → existing chunk processing → assistant
message with `response_id` metadata (seeds the next continuation) → unchanged persistence.

**Compatibility**: default behaviour (`http`, continuation off) is unchanged in this delivery
(R7); defaults may change later only through the separate decision in "Deferred". Persisted data
is untouched (continuation trims only the request). Config additions are additive.

**Dependencies**: add `openai[realtime]` (or `websockets>=13`) to the plugin's `pyproject.toml`.

### Steps

Phase 0 — probe (throwaway script under `prompt-cache-lab/tmp`, no plugin changes)
1. [done] Open the socket with the SDK (`websocket_base_url=wss://chatgpt.com/backend-api/codex`,
   `OpenAI-Beta` header, token via the application's auth manager — no manual refresh handling).
2. [done] Establish the minimal accepted request: no item ids / no `client_metadata` / no identity
   headers; then add each option and record acceptance, errors, event shapes, cached tokens.
3. [done] Confirm chaining (`previous_response_id`) and the `generate: false` warm-up; run 6 rounds on
   gpt-6.2-sol and compute served share. Confirm tool round-trips (`additional_tools`,
   function call, output) once messages work.
4. Write the findings into the plugin README's protocol section (Phase 3) and update this plan's
   assumptions.

Phase 1 — transport (messages and tools)
5. Connection + pool module with unit tests against an in-process fake WebSocket server
   (`websockets.sync.server` on `ws://127.0.0.1`): handshake headers, frame shape, event mapping,
   ping/idle, one in-flight request, reconnect-once, idle reaping, `close()` on shutdown.
6. Provider dispatch, config keys and validation; debug-log fields; `websocket` path for
   messages and tools; warm-up option; journaling of warm-up requests.
7. Continuation over the socket with the not-found retry; unit tests.
8. Plugin suite, ruff/black/pyright; integration test (`integration`, `chatgpt`): connect,
   two-round chain, tool call round-trip.

Phase 2 — benchmark and proof
9. `prompt-cache-lab` plan variants: `gpt-6.2-sol-ws`, `gpt-6.2-sol-ws-warm`, `gpt-5.6-sol-ws`
   (overrides `transport = "websocket"`); records carry `transport` (new field, schema doc).
10. Run the variants (3 repeats) next to the HTTP and Codex control results; report six values,
    served-vs-expected and cost; identity A/B (originator/User-Agent/client_metadata) recorded
    in the benchmark README.
11. API-mode check: integration test with `api` marker on the public API proving continuation
    (`store: false`) preserves responses and trims requests.

Phase 3 — docs
12. Update README (config keys listed explicitly), `docs/` where the provider config is
    documented, benchmark README; publish `prompt-cache-lab` changes on request. Report the
    affected config keys to the user. Default flips stay deferred.

### Implementation decisions and open questions

- SDK vs raw socket: use `client.websocket_connect` for connection/auth/reconnection helpers;
    use the raw `websockets.sync` connection only if `client_metadata`/`generate` cannot be sent
    through the typed session (probe decides). Reversible.
- Warm-up default: off (changes request counts and accounting); benchmark decides whether to
    recommend it. Reversible, documented.
- Pool key per session vs per account: per session (Codex: one connection per thread; preserves
    routing affinity). Per-account would multiplex; not needed now. Reversible.
- Resolved by the user: if the backend refuses the socket without Codex identity headers,
  the Codex-equivalent identity becomes the default (no further ask needed).
- Open: public-API WebSocket equivalent — out of scope unless the probe shows one exists.

### Documentation

- `plugins/openai_responses/README.md`: "WebSocket transport" section (what it does, config
  keys, requirements and caveats: undocumented ChatGPT-backend endpoint, 60-minute cap, ChatGPT
  auth only in this iteration, no HTTP fallback), continuation defaults per mode, protocol notes
  from the probe (which headers/metadata mattered).
- `prompt-cache-lab/benchmark/README.md`: variants, identity A/B results, comparison table vs
  HTTP and Codex; `docs/schema.md` for the `transport` field.

### Task checklist

- [x] Phase 0 probe script and findings (steps 1-4) — findings above; README protocol notes land in step 12
- [x] Connection + pool module with fake-server unit tests (step 5)
- [x] Provider dispatch, config, validation, debug fields, tools, warm-up (step 6)
- [x] Continuation over the socket with not-found retry (step 7)
- [x] Suite/lint/type pass (676 passed, ruff/black clean, no new pyright categories) + gated live socket test (step 8)
- [x] Benchmark variants, runs, report, identity A/B (steps 9-10) — identity not required (probe), results above
- [x] API-mode continuation proof (step 11)
- [x] Docs + config-key report (defaults deferred) (step 12)

### Requirement verification

- R1: fake-server unit tests prove frame/event parity through the provider's `stream_api`;
  the gated `integration`+`chatgpt` test proves the live socket end-to-end through the real
  provider; the benchmark run (R6) exercises the production path repeatedly.
- R2: unit tests for chaining and the not-found retry on both transports; live chatgpt
  integration test for the socket; `api`-marked integration test for API-key HTTP (opt-in
  on both; defaults untouched, R7).
- R3: fake-server and live tests include a tool round-trip; a unit test asserts that a
  configured `websocket` transport never issues an HTTP request (error surfaces instead).
- R4: unit tests for header/metadata construction in both identity modes; probe findings and
  benchmark A/B recorded in the README.
- R5: unit tests for pooling, single in-flight request, reaping, reconnect-once, shutdown close.
- R6: benchmark report for the `-ws` variants vs HTTP and the Codex control (served share,
  six values, cost), reviewed by the user.
- R7: existing provider unit tests pass unchanged with no new keys set; the config-key list in
  the README matches the schema (`get_ui_elements`/config reference) and is reported to the user.

### Additional implementation verification

- Thread hygiene: no leaked reader threads after `close()`/shutdown (assert in tests).
- Token expiry mid-connection: simulated 401 close → reconnect with refreshed headers.
- Benchmark cache accounting unchanged: HTTP variants re-run alongside produce the same six
  values as before.

## Completion Notes

- Outcome: opt-in WebSocket transport for the `openai_responses` provider with
  `previous_response_id` continuation, warm-up option, pooled per-session connections with
  reconnect-on-stale-socket, tools over the socket, request-debug visibility; continuation anchor
  extended to `function_call` outputs. Defaults unchanged (R7). Public-API continuation proven.
- Requirement evidence: R1–R5, R7 by unit tests (35 WebSocket tests + 2 extension tests), the
  gated live socket test, the gated public-API test and the live smoke; R6 benchmark run with the
  tables above — gpt-5.6-sol reaches the control level (99 %) at a 1k prefix; gpt-6.2-sol
  reaches 83 % at a 1k prefix (below its caching threshold for the first rounds) and 99 % at a
  10k prefix (36/36 rounds), the control's level.
- Verification performed: plugin default suite 676 passed; ruff/black clean; pyright: no new
  error categories (pre-existing findings in the provider and debug extension untouched); gated
  tests run with the gates enabled (`api`+`saved_credentials` with the benchmark login;
  `integration`+`api`+`openai` with `OPENAI_API_KEY`); prompt-cache-lab 48 tests, ruff clean.
- Findings and deviations: (1) the continuation state is connection-bound → full-history retry
  after reconnects; (2) gpt-6.2-sol caches only from ≈4–5.5k-token prefixes and still misses ≈10 %
  of later rounds over the socket, with partial hits suggesting replica routing — a backend
  behaviour the client cannot fix; the Codex control's ≈99 % came with a 17k prefix from turn one;
  (3) the server closes idle connections within minutes → reconnect fix added after the first
  benchmark run exposed it; (4) the warm-up has no measurable effect at these prefix sizes.
- Unresolved / deferred: the default change is implemented but uncommitted (awaiting the user's
  commit confirmation); the OpenAI report has not been updated with these findings; nothing is
  committed (Crystal Lattice and prompt-cache-lab changes are in the working tree;
  `prompt-cache-lab/tmp/` holds the probe and is not git-ignored there). Open question for the report: why gpt-6.2-sol caches nothing below
  ≈4–5.5k-token prefixes while gpt-5.6-sol caches from 1.3k, and why HTTP never caches 6.2.
