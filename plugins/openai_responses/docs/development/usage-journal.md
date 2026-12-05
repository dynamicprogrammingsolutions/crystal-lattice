# ChatGPT usage journal

This page describes the append-only ChatGPT usage journal: what it records,
where it lives, how the provider and usage extension write it, and how it can
be inspected by date.

## Purpose

The journal gives ChatGPT-backed usage a durable, reconstructable history:

- every captured ChatGPT rate-limit snapshot (usage-percent history, including
  reset-time changes);
- every ChatGPT-backed request's estimated usage together with the
  rate-limit snapshot observed on the same response (usage contributors);
- manual reset markers appended from the UI so usage totals can start
  counting from a chosen point.

The journal is **append-only**: records are never rewritten or truncated by
the platform. There is no automatic rotation; date-based filtering and CSV
export are the inspection path.

## File location

Default path: `auth/chatgpt-usage-journal.ndjson`, a sibling of
`auth/chatgpt-rate-limits.json`. Resolution follows the same chain as the
rate-limits file (`chatgpt_usage_journal_path` override, credentials-path
sibling, `CRYSTAL_DATA_DIR`, cwd) — see `resolve_usage_journal_path` in
`chatgpt_usage_journal.py`.

Usage files are user-owned data, so their default root is the Crystal data
directory (`CRYSTAL_DATA_DIR`, default `~/.crystal`) rather than the active
config file location (`CONFIG_DIR`), which can point at copied config assets
(for example in the cloud runtime). On a normal install both point at
`~/.crystal`, so existing files stay where they are.

## Record format

One JSON object per line (NDJSON). All records carry a UTC `timestamp`.
Snapshot and request records also carry the request's `session_id` (from the
core request context) and `working_directory` (resolved to an absolute path),
so usage contributors can be attributed per session and per workspace; both
fields are omitted when unavailable.

`rate_limit_snapshot` — appended by the provider whenever ChatGPT rate-limit
headers are captured, even if the request later fails:

```json
{
  "type": "rate_limit_snapshot",
  "timestamp": "2026-09-19T10:00:00Z",
  "source": "x-codex-headers",
  "plan_type": "plus",
  "session_id": "0e0a...",
  "working_directory": "/Users/me/Dev/project",
  "snapshots": [ { "limit_id": "codex", "primary": { "used_percent": 42.0, "window_minutes": 300, "resets_at": 1775995500 }, "secondary": null, "credits": null } ]
}
```

`request_usage` — appended by the usage extension when a ChatGPT-backed
response's usage is finalized (exactly one record per response, on both the
streaming and non-streaming paths):

```json
{
  "type": "request_usage",
  "timestamp": "2026-09-19T10:00:01Z",
  "response_id": "resp_...",
  "model": "gpt-5",
  "service_tier": "default",
  "session_id": "0e0a...",
  "working_directory": "/Users/me/Dev/project",
  "input_tokens": 1000,
  "cached_tokens": 800,
  "cache_write_tokens": 0,
  "output_tokens": 50,
  "reasoning_tokens": 5,
  "estimated_cached_tokens": 800,
  "uncached_tokens": 200,
  "new_tokens": 200,
  "waste_tokens": 0,
  "cache_efficiency": 1.0,
  "estimated_cost": 0.001234,
  "usage": { "...": "projected raw usage payload" },
  "rate_limits": { "captured_at": "2026-09-19T10:00:00Z", "snapshots": [ "..." ] }
}
```

`cached_tokens` holds the effective cached-read count: the backend-reported
counter (`usage.input_tokens_details.cached_tokens`) whenever the response
carried one, otherwise the turn-aware fallback estimate for ChatGPT mode (see
[Cost estimation](cost-estimation.md)); `estimated_cached_tokens` is written
only when that fallback estimate was used. The prompt-cache accounting
fields compare the request with the previous request of the same session:
`uncached_tokens` is `input_tokens - cached_tokens`, `new_tokens` the input
the request added, `waste_tokens` the input the session had already sent and
processed again (`input - new - cached`) and `cache_efficiency` the ratio
`new_tokens / uncached_tokens`, assuming the 30-minute cache TTL (a request
more than 30 minutes after the previous one counts its whole uncached input
as new; see
[Cost estimation](cost-estimation.md#cache-accounting-new-input-waste-efficiency)).
Records written before the fields existed carry none of them.
`rate_limits` carries the snapshot observed on the same
response — taken from shared provider state when available, otherwise from
the latest persisted rate-limits file — so each request's plan-limit state
(left percentage, next reset time) can be reconstructed.

`usage_reset` — appended by the `chatgpt-auth-app` reset action:

```json
{ "type": "usage_reset", "timestamp": "2026-09-19T12:00:00Z", "source": "chatgpt_auth_app" }
```

## Write path

- The provider's `_capture_chatgpt_rate_limits` (called at stream creation)
  persists the latest merged snapshot to `chatgpt-rate-limits.json` as
  before, stashes the parsed snapshots in shared provider state under
  `_openai_responses_chatgpt_rate_limit_snapshots`, and appends the
  `rate_limit_snapshot` journal record.
- The usage extension's `_build_usage_metadata` appends the
  `request_usage` record when the effective auth mode is `chatgpt`.
- Each response is journaled at most once: before appending, the extension
  skips records whose `response_id` is already present in the journal, so
  re-finalize/rebuild paths (for example a session re-render) cannot
  duplicate records.
- All journal writes are best-effort: failures are swallowed and never break
  the request pipeline.
- Journaling is ChatGPT auth mode only. API-key requests keep the existing
  per-session usage/cost behavior.

## Configuration

Usage-extension config keys:

- `cost_bucket` (string, default `openai-responses`): base name of the
  provider-defined cost bucket used by the generic cost tracking plugin. The
  provider appends the active endpoint suffix (`-chatgpt` for the ChatGPT
  backend, `-api` for the OpenAI API) to form the final bucket — for example
  `openai-responses-chatgpt`, or `openai-chatgpt` / `openai-api` with
  `cost_bucket: "openai"`. The final bucket is always defined by the provider.
- `track_chatgpt_usage_journal` (boolean, default `true`): appends request
  usage and snapshots to the journal. Set to `false` to stop journaling.
- `chatgpt_usage_journal_path` (string, optional): journal file override.
- `track_chatgpt_usage_summary_csv` (boolean, default `true`): also appends
  the simplified summary CSV row whenever a journal record is written. Set
  to `false` to write only the NDJSON journal.
- `chatgpt_usage_summary_csv_path` (string, optional): summary CSV file
  override.

## Simplified summary CSV

Alongside the journal, a simplified CSV is appended at the same time as each
journal record. Default path: `auth/chatgpt-usage-summary.csv`, a sibling of
the journal (or the `chatgpt_usage_summary_csv_path` override).

Columns:

```csv
time,working_directory,session_id,estimated_cost,total_cost,used_percent
2026-09-19T10:00:01Z,/Users/me/Dev/project,0e0a...,0.001234,0.01234,42.0
```

- `time` — the record's UTC timestamp;
- `working_directory` / `session_id` — the request's absolute workspace and
  session id (empty for reset markers);
- `estimated_cost` — the record's own estimated cost (empty for snapshots
  and reset markers);
- `total_cost` — estimated cost accumulated since the most recent reset
  marker (computed from the journal, so it includes the record being
  summarized; `0` on reset rows);
- `used_percent` — the primary-window used percent carried by the record's
  rate-limit snapshot (empty when none was captured).

Reset markers append a zeroed-`total_cost` row so the reset boundary stays
visible in the simplified view. The CSV is append-only, best-effort, and
disabled with `track_chatgpt_usage_summary_csv: false`.

## Reading the journal

`chatgpt_usage_journal.py` provides readers used by the UI report and the
inspection script:

- `iter_journal_records(path, from_dt, to_dt)` — inclusive date filtering;
- `totals_since_last_reset(path, ...)` — request/token/cost totals after the
  most recent reset marker;
- `latest_rate_limits(path, at_dt=...)` — left percentage and next reset
  time at a specific point in time;
- `percent_history(path, ...)` — chronological per-window percent entries;
- `export_journal_csv(path, target, ...)` — CSV export (one row per snapshot
  window, request, or reset).

The `chatgpt-auth-app` plugin reads the same journal with a self-contained
reader (`chatgpt_auth_app/usage_journal.py`) so the application plugin stays
dependency-free; the journal file format is the shared contract.

CLI inspection:

```bash
python plugins/openai_responses/scripts/inspect_chatgpt_usage_journal.py
python plugins/openai_responses/scripts/inspect_chatgpt_usage_journal.py \
    --from 2026-09-01 --to "2026-09-19 14:30"
python plugins/openai_responses/scripts/inspect_chatgpt_usage_journal.py \
    --at "2026-09-19 14:30"
python plugins/openai_responses/scripts/inspect_chatgpt_usage_journal.py \
    --csv out/usage.csv
```

`--from`/`--to`/`--at` accept a date (`2026-09-19`) or date and time
(`2026-09-19 14:30`) interpreted in the server's own timezone.

## API-equivalent cost per 1% of plan usage

Two maintainer scripts turn the journal into a per-request cost
reconstruction and attribute that cost to the plan-limit percentage drops the
requests caused. The logic lives in `chatgpt_usage_cost` (generic, no I/O
beyond the journal and the pricing snapshot); the scripts are CLI wrappers.

```bash
python plugins/openai_responses/scripts/reconstruct_chatgpt_api_equivalent_usage.py \
    --out-dir out/usage \
    --period "sep_oct=2026-09-24=2026-10-24" --period "last24h=end-24h=end"

python plugins/openai_responses/scripts/report_chatgpt_usage_per_percent.py \
    --requests-csv out/usage/sep_oct.requests.csv --period-name sep_oct \
    --out-dir out/usage --summary-csv out/usage/summary.csv
```

The reconstruct script reads every `request_usage` record (journal path and
pricing snapshot are options; defaults follow `resolve_usage_journal_path`
and the checked-in snapshot) and writes `requests_all.csv` for the whole
journal plus `<period>.requests.csv` per `--period name=from=to`. Boundaries
accept `start`, `end`, `now`, anchor offsets such as `end-24h`, ISO dates
(midnight in `--time-zone`) and offset-aware datetimes. It also writes the
prompt-cache accounting (see [Cache accounting](cost-estimation.md#cache-accounting-new-input-waste-efficiency))
for the whole journal and per period: `cache_{sessions,models,days,totals}.csv`
plus `cache_stats.md`, and `<period>.cache_*.csv` plus
`<period>.cache_stats.md`. The journal's cached tokens are the backend's
counter on every record, so earlier periods are comparable with the debug-log
period; the rows are accounted over the whole journal before a period is cut,
and the statistics document states that prefix stability is not verified for
journal rows (no request content) and how many sizeable sessions per model
received cached tokens at all. The report script
re-runs the attribution for one period CSV and writes
`<period>.percent_events.csv` (one row per observed drop),
`<period>.percent_points.csv` (one row per 1% point, multi-point drops split
evenly), `<period>.report.md`, and upserts the headline row into
`--summary-csv`. Both per-percent CSVs carry the assigned cost, the request and
token counts, the model list (`models`, dominant first) with the dominant
model's cost share, and the average context (`avg_context_tokens`: mean input
tokens per assigned request).

### Correction model

- **Cached tokens** use the backend-reported counter
  (`cached_tokens_backend_reported`, `usage.input_tokens_details.cached_tokens`)
  whenever the record carries it; it is what the prompt cache actually served
  and is trusted without correction (`cached_tokens_source = backend`). Only
  the oldest records, written before the backend reported the counter, fall
  back to `estimated_cached_tokens` (`cached_tokens_source = estimated`), set
  to `0` when the previous request of the same session is older than
  `--cache-gap-minutes` (default 10) because the cache is assumed to have
  expired. Records with neither value get `cached_tokens_source = none`.
- The journal-time estimate is the previous request's input size under the
  same session; it assumes the prompt prefix did not change and does not know
  what the backend actually served. To find out whether a cache miss is caused
  by a prefix change from this client, enable the request debug log (see
  "Request debug log" in the README).
- **Cache writes**: ChatGPT-backed usage never reports `cache_write_tokens`.
  With `--cache-write-model non_cached_input` (default) the non-cached input
  tokens of requests with at least `--cache-write-min-tokens` (default 1024)
  input tokens are priced at the published cache-write rate (input rate as the
  fallback, like the runtime estimator). `none` keeps only the reported
  counter. Both totals are written so the effect stays visible.
- **Zero-remaining usage** is excluded: a request made while the primary or
  secondary `codex` window was already at `used_percent >= 100` (credit-funded
  or at the limit) never counts toward the per-percent cost. The request that
  reaches 100% itself still counts.
- Every request is priced at one `--service-tier` (default `standard`).

### Percent-drop attribution

`used_percent` is an integer reading that jitters by a point under
concurrency. Within one plan window the running maximum is tracked; a drop of
at least `--window-reset-threshold` points (default 10), a window-length
change, or a forward jump of `resets_at` starts a new window. A **drop event**
is the first request whose reading raises the running maximum; every request
since the previous event — including the triggering one — is assigned to it.
Trailing requests after the last event of a window (plateaus at 100%,
credit-funded bursts) stay unassigned, and events whose requests were all
excluded are reported as `credit_funded` without counting toward the points.

```text
cost per 1% = cost of requests assigned to counted drop events / counted points
```

The per-request CSV carries the original usage fields, the corrected and
modeled token buckets, the applied prices, the cost components, the percent
level before/after, the exclusion flag, and the assigned `event_id`, so the
reports can be rebuilt from the CSV alone (`rows_from_csv`).

## Cost buckets and the generic cost tracking plugin

The provider emits the `cost_tracking` capability tag, which enables the
generic cost tracking plugin (`plugins/cost-tracking`). The usage extension
stamps the provider-defined bucket into message metadata as `usage_bucket`
(see the `cost_bucket` config key above), alongside the usage and estimated
cost metadata the cost tracking extension records. See
`plugins/cost-tracking/docs/` for the store, the footer total, and the
report/reset actions.

The usage extension no longer contributes a chat status-bar element: the
stateless per-message cumulative total (`show_usage_status_total`) was
retired in favor of the cost tracking plugin's store-backed session total,
aggregated by workspace and session id. Per-message footers (turn cost,
token cumulatives) are unchanged.

## UI

The `chatgpt-auth-app` plugin exposes session actions (gated to OpenAI
Responses sessions with `auth_mode` `auto` or `chatgpt`):

- **Show ChatGPT usage report**: totals since the last reset marker, current
  left percentage and next reset time per window, and percent-history
  summary. The report display embeds a `from`/`to` text form; the
  **Apply date range** follow-up action re-runs the report narrowed to the
  inclusive range (dates and optional times in the server's timezone).
- **Reset ChatGPT usage tracking**: appends the `usage_reset` marker after a
  confirm dialog. Journal history is preserved.
- **Show ChatGPT account status** additionally shows estimated usage
  accumulated since the last reset.