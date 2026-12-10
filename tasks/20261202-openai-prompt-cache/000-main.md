# OpenAI Responses: prompt-cache reporting, boundaries and benchmark

Make prompt caching on the OpenAI Responses provider (ChatGPT and API modes)
measurable, report it faithfully, and evaluate explicit cache boundaries on
GPT-5.6+ models with a benchmark. Covers the earlier cache investigation work
(already delivered) and the remaining boundary/debug-log/benchmark work.

## Requirements checklist

- [x] API-equivalent ChatGPT cost reconstruction uses the backend-reported
  `cached_tokens` instead of the client-side estimate (Change B).
- [x] ChatGPT-mode requests keep the leading system/developer message in
  `input` (sent as `developer`) instead of moving it to top-level
  `instructions`, on all current model lines and across native compaction
  (Change A).
- [x] Tests that only need locally saved login credential files use the
  `saved_credentials` marker; only the human-driven login tests are `manual`.
- [x] The message footer reports cached tokens (both auth modes), backend
  cache writes, and a modeled cache-write figure for ChatGPT mode.
- [x] The request debug log records what was actually sent (rendered prompt
  included), one response record per request, retries, and the session id.
  *(Delivered through the core `prepare_request` hook — see 020.)*
- [x] The provider can place OpenAI explicit prompt-cache breakpoints
  (`prompt_cache_options`, `prompt_cache_breakpoint`) on the stable prefix
  for GPT-5.6+ models, opt-in, with the markers never stored in history.
- [x] A cache benchmark script measures hit rate and cost per variant
  (implicit, TTL 12h, implicit + explicit breakpoints, explicit-only) across
  the three current model lines and reports whether the ChatGPT backend
  accepts the explicit fields.
- [x] The decision (default variant or no change) is recorded in
  `docs/development/cost-estimation.md`.

## Subtasks

- [x] `tasks/20261202-openai-prompt-cache/010-cache-reporting-and-system-prompt.md`
- [x] `tasks/20261202-openai-prompt-cache/020-cache-boundaries-debug-log-and-benchmark.md`
  — Depends on `tasks/20261202-core-prepare-request-hook.md`.

## Supporting details

Facts from the investigation (2026-11-17 → 2026-12-02 usage journal, debug log,
live probes, OpenAI docs):

- Daily miss rate (cached/input < 0.5, requests ≥ 20k input) is a steady
  state, not new: gpt-5.6-sol 15–25 % every day (mean ratio 0.72–0.89),
  gpt-6.2-sol ≈ 50 %, gpt-6.2-astra ≈ 55 %, gpt-6.1-sol ≈ 50 %. On 2026-12-02
  09:17–09:23 UTC session `ad7c01ec…`: gpt-6.1-sol 0/7 full hits (one partial
  17,920 = tools + developer block), gpt-5.6-sol 5/10 hits, alternating within
  the same minute.
- Client side was verified stable on those requests: same tools hash, same
  `prompt_cache_key`, same params, append-only history, rendered prompt static
  (46,938 chars persisted as `compiled_content`; the visible system message
  keeps the `{{…}}` template by design). Misses are backend lookup failures
  for the latest boundaries; the tools boundary (3,712 tokens) still matches.
- OpenAI docs (GPT-5.6+): implicit mode (default) breaks at the latest user
  message / last tool response / last initial developer message; explicit
  mode needs `prompt_cache_options.mode = "explicit"` plus
  `prompt_cache_breakpoint: {"mode": "explicit"}` on a content block inside an
  input message (not on tools, not on top-level `instructions`); up to 4
  writes per request, an implicit breakpoint uses one; TTL `30m` (1.25×) or
  `12h` (2.5×), reported as `cache_write_tokens` with
  `cache_write_tokens_details.ttl_30m_tokens/ttl_12h_tokens`; explicit-only
  with no breakpoints disables caching; ChatGPT mode has never reported
  cache-write charges (`cache_write_tokens` always 0).
- The Codex CLI (same ChatGPT backend) sends only `prompt_cache_options:
  {ttl}`; explicit breakpoints on `function_call_output` are undocumented —
  both must be probed before relying on them.
- Core ordering (verified): extensions run inside `provider.initialize_request`
  before features; the core persists the post-feature native list, so
  feature-time changes to the sent body leak into history unless the core
  offers a request-only stage (the `prepare_request` hook task).
- Original debug-extension defects found on 2026-12-02: fingerprints taken
  before the system-message feature rendered (and twice per request because
  the core runs two `initialize_request` chains), response record never
  written (raw usage key stripped by the usage extension), `session_id`
  empty. Ruled out: retries (token valid to 2026-12-05), dynamic prompt
  content (TASKS/AGENTS files unchanged in the window).

Decisions: hybrid variant (implicit + explicit breakpoints on the developer
block and the last user message, request TTL) is the candidate; explicit-only
is kept only as a benchmark variant because tool outputs may not carry
breakpoints.

## Open requirement questions

- Resolved 2026-12-02 by the capability probe: the ChatGPT backend rejects
  `prompt_cache_options` and `prompt_cache_breakpoint` (text blocks and tool
  outputs) on all three current lines; ChatGPT mode stays implicit-only and
  the explicit controls are API-key-mode opt-ins. Matrix runs on the ChatGPT
  endpoint were therefore not performed.

Status: complete (see the subtasks' completion notes).
