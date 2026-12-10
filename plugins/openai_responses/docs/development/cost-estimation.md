# Cost estimation

This page describes how the `openai_responses` bundle estimates dollar cost
for API-key and ChatGPT auth modes, including the pricing snapshot format,
token-bucket splitting, and ChatGPT-specific caveats.

## Pricing snapshot

The checked-in pricing snapshot at
`src/openai_responses_plugins/data/openai_model_pricing.json` is the runtime
source of truth for estimated dollar cost. Refresh it from the official
OpenAI pricing page with:

```bash
python plugins/openai_responses/scripts/refresh_openai_responses_pricing.py
```

See [Model update](model-update.md) for the full model-update runbook.

The `pricing_snapshot_path` provider config key can override the checked-in
snapshot path when needed.

## Persisted usage boundary

The provider passes the complete response `usage` object to the usage extension
as transient private metadata. The extension uses that object to calculate
token fields, cached tokens, cost, turn totals, service tier, and
display metadata.

Persisted core and provider-native usage metadata retains this explicit
allowlist:

- `input_tokens`
- `input_tokens_details.cached_tokens`
- `input_tokens_details.cache_write_tokens`
- `output_tokens`
- `output_tokens_details.reasoning_tokens`
- `completion_tokens_details.reasoning_tokens`
- `total_tokens`

The root fields and detail fields reported by current OpenAI Responses usage
remain inspectable, along with the compatibility completion-token reasoning
path used by the extension. Other provider usage roots and nested detail fields
are transient and are not retained in the session. This includes
ChatGPT/Codex `usage.attribution`, whose items and request fields can grow with
request history, as well as any future upstream field that has not been
adopted into the local usage contract.

Existing monolithic JSON sessions created before this behavior can be cleaned
with the maintenance command described in
[Usage persistence sanitization](usage-sanitization.md).

## Snapshot format

Each model entry has a top-level `pricing` block (the standard-tier
projection) and a `service_tiers` mapping with per-tier rates. The supported
tiers are `standard`, `batch`, `flex`, and `fast` (the obsolete name
`priority` is accepted for compatibility).

Each tier pricing block has up to four token-price columns:

- `input_per_1m`: ordinary input tokens (dollars per 1M tokens)
- `cached_input_per_1m`: cached-read tokens (cache hits)
- `cache_write_per_1m`: billable cache-write tokens (GPT-5.6+; omitted on
  legacy models)
- `output_per_1m`: output/completion tokens

## Token-bucket splitting

The cost estimator splits `usage.input_tokens` into three mutually exclusive
input buckets so the same token is never charged twice:

```text
cached_read_tokens    = max(0, usage.input_tokens_details.cached_tokens)
cache_write_tokens    = max(0, usage.input_tokens_details.cache_write_tokens)
ordinary_input_tokens = max(0, input_tokens - cached_read_tokens - cache_write_tokens)
```

The estimated cost is:

```text
estimated = (
    ordinary_input_tokens * input_per_1m
  + cached_read_tokens   * cached_input_per_1m
  + cache_write_tokens   * cache_write_per_1m
  + output_tokens        * output_per_1m
) / 1_000_000.0
```

## Fallbacks and clamping

When `cache_write_tokens > 0` but the resolved pricing block has no
`cache_write_per_1m` (e.g., a legacy model with only three price columns),
the estimator falls back to `input_per_1m` for the cache-write bucket so the
model remains estimable.

When the reported detail counters are inconsistent (their sum exceeds
`input_tokens`), the estimator reduces the larger counter to fit and clamps
`ordinary_input_tokens` to zero. This keeps cost estimation deterministic and
non-negative without rejecting the whole payload.

## Implicit cache writes

GPT-5.6 implicit caching can create a billable managed cache write even when
the client does not add an explicit cache breakpoint. The estimator uses the
reported `cache_write_tokens` counter; it does not infer write tokens from
prompt shape, cache keys, or estimated cache hits.

## ChatGPT cached tokens

ChatGPT-backed Responses usage prices the backend-reported
`usage.input_tokens_details.cached_tokens` counter: it is what the prompt
cache actually served and is trusted as is, for pricing, turn totals, the
`cached` footer, and the usage journal. The counter has been reported by the
ChatGPT backend since the journal's first records (September 2026).

Only when a response carries no `cached_tokens` counter (responses from before
the backend reported it) does the extension fall back to a turn-aware estimate
of the cached tokens. That estimate is kept separate from the raw provider
usage payload in `usage_estimated_cached_tokens` and is displayed only when
`show_estimated_cached_tokens` is enabled.

The ChatGPT backend always reports `cache_write_tokens: 0`, so its footer
`cache write:` field shows the request's new tokens instead of a backend
write charge.
ChatGPT-backed messages instead carry `usage_cache_write_tokens_modeled`: the
non-cached input of a request with at least 1,024 input tokens, which is the
write an API-key request of the same shape would be billed for. The turn
cumulative and the journal's `cache_write_tokens` include it. It is a
reporting aid only and does not change the per-message cost.

### Cache accounting: new input, waste, efficiency

The displayed **cache write** is the backend-reported `cache_write_tokens`
when the backend reports a write charge (API-key mode), otherwise the tokens
the request **added** (`new_tokens`). Six values per request — three raw and
three derived — for request *k* of a session with input `I_k`, backend cached
`C_k` and previous input `I_{k-1}`:

| value | formula | footer / status bar | metadata | journal |
|---|---|---|---|---|
| input | `I_k` | `input:` | `usage_prompt_tokens_formatted` | `input_tokens` |
| cached | `C_k` | `cached:` | `usage_cached_tokens_formatted` | `cached_tokens` |
| new | `I_k − max(baseline, C_k)` | `cache write:` (when no backend write) | `usage_new_tokens` | `new_tokens` |
| uncached | `I_k − C_k` | `uncached:` | `usage_uncached_tokens` | `uncached_tokens` |
| waste | `I_k − new − C_k` | session: `waste:` | `usage_waste_tokens` | `waste_tokens` |
| efficiency | `new / uncached` | session: `cache eff:` | `usage_cache_efficiency` | `cache_efficiency` |

The baseline is `I_{k-1}`, or 0 for the first request of a session, after a
model switch, after an input shrink after compaction or a history edit, and
when more than the cache TTL passed since the previous request. The TTL is
the implicit cache's 30 minutes (`cache_accounting.DEFAULT_TTL_MINUTES`):
input last sent more than 30 minutes earlier is new input again, not waste.
The usage extension stamps `usage_timestamp` (UTC) on every response and
measures the gap from the previous item's stamp — items without a stamp never
reset on time. The reconstruction (`--cache-ttl-minutes`) and the debug-log
stats (`--ttl-minutes`) default to 30 as well. `uncached = new + waste`
always holds; waste is never negative because `new` is at most
`I_k − C_k`. The shared math lives in `cache_accounting.py`
(`cache_accounting`, `annotate_sequence`, `summarize`).

The footer's `cache write:` reads `usage_cache_write_effective` (+ `_source`:
`backend` or `new_tokens`); the backend's own charge stays in
`usage_cache_write_tokens_formatted` and the journal's `cache_write_tokens`
(the modeled API-equivalent write in ChatGPT mode). Session totals come from
the cost-tracking store (`cache_session_write_tokens` = the backend write of
rows that report one plus the new tokens of the other rows,
`cache_session_waste_tokens`, `cache_session_efficiency` = Σnew / Σuncached;
status bar `cache write:`, `waste:`, `cache eff:`).

`scripts/reconstruct_chatgpt_api_equivalent_usage.py` derives the terms for
every journal row (also for records written before the fields existed) and
writes `cache_sessions.csv`, `cache_models.csv`, `cache_days.csv`,
`cache_totals.csv` and `cache_stats.md` for the whole journal and — prefixed
with `<period>.` — for every `--period`; the rows are accounted over the whole
journal before a period is cut, so sessions keep their baseline at the period
boundary (the CSVs carry the waste priced at the input instead of the cached
rate). `scripts/cache_stats.py` does the same from the request debug log and
renders markdown tables and the statistics document; its `--period` adds
earlier periods from the journal to `cache_periods.csv` (the debug log only
reaches back as far as it exists). Both scripts render through
`cache_report.py` (`render_stats`, `period_model_rows`, `journal_basis`,
`session_cache_coverage`). The journal data-basis lines (`journal_basis`)
state that prefix stability is not verified for journal rows and count, per
model, the multi-request sessions with at least 10k input that received
cached tokens at least once (`session_cache_coverage`). The evidence report
for the backend operator is a one-off prepared from these outputs and is not
part of the plugin.

### Estimator logic (fallback)

The estimator considers user boundaries and usage-bearing assistant or
tool-call generations; tool results are ignored. Within one user turn, the
immediately previous generation's input is the cached-prefix candidate. If
that candidate is larger than the current input, the prefix is considered
invalidated by compaction or another history change and the estimate is `0`.

For the first generation after a user message, the estimator compares the
current input with both the first and last inputs from the preceding
populated turn:

- if current input is strictly greater than the previous turn's last input,
  reasoning is treated as preserved and that last input is the estimate;
- otherwise, the previous turn's first input is used as the conservative
  interleaved-reasoning estimate when it does not exceed current input;
- if even that interleaved candidate exceeds current input, the prefix is
  considered invalidated and the estimate is `0`.

The estimate is an observability and pricing heuristic, not a
provider-reported or billing-grade cache measurement. It does not expose the
inferred preserved/interleaved classification as metadata.

The same effective cached-token count and estimated cost are also appended to
the append-only ChatGPT usage journal together with the rate-limit snapshot
observed on the same response; see
[Usage journal](usage-journal.md).

## ChatGPT cost estimate caveat

ChatGPT users are generally governed by subscription limits/rate limits rather
than direct API per-token billing. The dollar value produced by this framework
is an **API-equivalent estimate** useful for comparison, not an invoice
amount.

For ChatGPT-backed requests:

- Cached-read tokens are estimated using the turn-aware heuristic described
  above; the estimate replaces `cached_tokens` for pricing.
- `cache_write_tokens` is **not** synthesized from the estimate. When the
  ChatGPT backend reports `cache_write_tokens`, the estimator prices it at the
  cache-write rate. When the backend omits `cache_write_tokens`, the estimate
  cannot include cache-write cost and reports only ordinary + cached-read +
  output. The usage footer explicitly reports when the write counter is
  absent.
- `service_tier: "default"` resolves to standard pricing;
  `service_tier: "fast"` (Fast mode) resolves to fast-tier pricing. The
  obsolete name `priority` — which the official API still reports in
  responses, and which is the only name the ChatGPT backend accepts on
  requests — normalizes to the same fast-tier prices.

## Explicit cache boundaries

Explicit cache-boundary support (`prompt_cache_options`,
`prompt_cache_breakpoint`) is intentionally unsupported for the current use
case. The framework relies on implicit caching and the session-owned
`prompt_cache_key`.

## Prompt cache reliability and explicit breakpoints (2026-12-02)

Measured from the usage journal for requests with at least 20k input tokens
(cached/input < 0.5 counts as a miss), the daily miss rate is a steady state:
gpt-5.6-sol 15–25 % every day since 2026-11-10 (mean ratio 0.72–0.89),
gpt-6.2-sol about 50 %, gpt-6.2-astra about 55 %, gpt-6.1-sol about 50 %.
Client-side causes were ruled out with the request debug log (stable tools,
cache key and parameters, append-only history, static rendered prompt): the
misses are backend lookups that fail for the latest boundaries while the tools
boundary (≈3.7k tokens) still matches.

The OpenAI explicit cache controls were probed live against the ChatGPT
endpoint on gpt-5.6-luna, gpt-6.1-terra and gpt-6.2-sol: `prompt_cache_options`
and `prompt_cache_breakpoint` are rejected (`invalid_parameter`, "not
supported on this model"), a breakpoint on a tool output is `unknown_parameter`.
The ChatGPT endpoint therefore stays implicit-only (the Codex CLI subset:
`prompt_cache_key` plus automatic breakpoints) and the provider never sends
the explicit fields in ChatGPT mode.

Decision: keep the implicit defaults for every auth mode. `prompt_cache_ttl`,
`prompt_cache_mode` and `prompt_cache_breakpoints` remain available as opt-ins
for API-key requests on GPT-5.6+; their benefit there is unmeasured because
the comparison matrix is void on the ChatGPT endpoint. Re-run
`scripts/benchmark_prompt_cache.py probe` when a backend change is suspected.

Related finding: a gpt-6.1-sol request with about 304k input tokens (session
`4ba86594…`, 404 items) failed three times with a message-less `error` event
while gpt-5.6-sol accepted 287k input the same hour; the provider now keeps the
event's fields in the error message so the cause stays visible. Compact long
sessions (native compaction) before they reach that size.
