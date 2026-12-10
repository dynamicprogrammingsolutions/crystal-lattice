# Prompt-cache accounting: write, waste, efficiency, stats and OpenAI report

Adopt a precise vocabulary for prompt-cache reporting, surface it in the
message footer and the session totals, produce detailed statistics from the
request debug log and usage journal (per session and per model), and prepare
an evidence report for OpenAI about the ChatGPT endpoint's cache behaviour.

## Definitions (agreed 2026-12-04, revised the same day)

Six values per request — three raw and three derived — for request *k* of a
session with input `I_k`, backend cached `C_k` and previous input `I_{k−1}`:

| value | formula | meaning |
|---|---|---|
| input | `I_k` | the request's input tokens |
| cached | `C_k` | tokens served from the prompt cache |
| new | `I_k − max(baseline, C_k)` | the input the request added; what a cache must write |
| uncached | `I_k − C_k` | tokens processed at the full input price (stored derived field) |
| waste | `I_k − new − C_k` | input the session had already sent, processed again; never negative |
| efficiency | `new / uncached` | share of uncached processing that was genuinely new |

Baseline = `I_{k−1}`, or 0 for the first request of a session, a model
switch, an input shrink (compaction, history edits) and a gap longer than the
30-minute cache TTL (input last sent earlier is new input again).

Displayed "cache write": the backend `cache_write_tokens` when the backend
reports a write charge (> 0; the ChatGPT backend reports 0), otherwise
`new` (`new_tokens` in metadata and journal; every formula uses `new`).

Corrections applied during implementation: (1) "cache write" is one displayed
field fed by the backend figure or `new`; (2) 30-minute TTL rule; (3)
`cacheable` removed and the derivation reordered to `baseline → new → waste →
efficiency` with `uncached` as a derived stored value only; (4) the reports
show only the six values (no cached %, amplification or priced waste) and
explain 100 % efficiency with a simplified example in familiar terms.

## Requirements checklist

- [x] The message footer shows `uncached` (the former modeled `cache write≈`)
  and `cache write` (new tokens) in addition to the existing fields; the
  backend write charge in API-key mode is labelled `write billed`. Waste is
  not shown per message.
- [x] The session totals (cost-tracking status bar) show the raw token totals
  for cache write and waste and the percent efficiency in addition to the
  existing fields.
- [x] The usage journal records `uncached_tokens`, `new_tokens`,
  `cacheable_tokens`, `waste_tokens`, `cache_efficiency` per request
  (omitted on resets); the API-equivalent cost reconstruction computes the same
  accounting for every journal row (including historical ones) and reports
  session, model and day totals.
- [x] A stats script turns the request debug log into per-request CSV,
  per-session, per-model and per-day tables and a markdown report.
- [x] An evidence report for OpenAI (markdown, generated from the stats) shows
  the issue with the stable-prefix evidence and the per-session/per-model
  numbers.
- [x] Docs: README (terms, footer fields, scripts), `cost-estimation.md`
  (formulas and surfaces), `usage-journal.md` (new fields), cost-tracking
  README and development overview (session totals, store columns, labels).

## Execution plan

Status: Approved (2026-12-04) — executed.

### Design

- **Shared accounting module** `openai_responses_plugins/cache_accounting.py`:
  pure functions — `cache_accounting(...)` returning the per-request terms,
  `annotate_sequence(entries, input_field=, cached_field=)` adding the terms
  to chronological entries, `summarize(entries, key, cached_field=)` producing
  group totals (efficiency, amplification, cached fraction). Used by the usage
  extension, the cost reconstruction, the stats script; the cost-tracking
  store sums the per-item terms.
- **Reset rule**: no previous request for the session, model changed, or
  input shrank. On a reset the uncached input counts as cache write, waste is
  0 and cacheable is `None`, so `uncached = write + waste` always holds and
  group efficiency stays well defined. Time gaps never reset.
- **Usage extension**: the latest earlier item with usage in `base_native`
  is the baseline (`usage.input_tokens`, `usage_model`); terms stored as
  `usage_uncached_tokens`, `usage_new_tokens`, `usage_cacheable_tokens`,
  `usage_waste_tokens`, `usage_cache_efficiency` (+ formatted) and written to
  the journal.
- **Footer**: fields `uncached` (`uncached:`) and `new_tokens`
  (`cache write:`); the backend field keeps its key `cache_write` but is
  labelled `write billed:`; the modeled `cache write≈` element is removed
  (`estimated_cache_write` is accepted as an alias of `uncached`).
- **Cost tracking**: `uncached_tokens` / `new_tokens` / `waste_tokens` columns
  in `cost_requests` (migrated in place), summed by `session_totals` into
  `cache_session_*` metadata; status bar elements `cache write:`, `waste:`,
  `cache eff:` (exists-gated); the `cache_write` cost item is labelled
  `write billed:`.
- **Reconstruction**: `build_request_rows` annotates every row
  (`cached_field="cached_tokens_corrected"`); `cache_tables(rows, tz)` and
  `waste_cost(row)` produce session/model/day tables; the script writes
  `cache_sessions.csv`, `cache_models.csv`, `cache_days.csv` and prints the
  per-model table.
- **Stats script** `scripts/cache_stats.py`: accounts over the whole debug log
  first (so sessions that started before the window keep their baseline), then
  cuts `--since`/`--until`; writes `cache_requests.csv`, the three tables,
  `cache_stats.md`, and with `--report openai`
  `openai_prompt_cache_report.md` (summary, what the client sends, terms,
  per model/day/session tables, the full request sequence of the session with
  the most waste, asks).

### Documentation

- `plugins/openai_responses/README.md`: terminology table, footer fields,
  scripts.
- `plugins/openai_responses/docs/development/cost-estimation.md`: "Cache
  accounting: write, waste, efficiency" (surfaces table, formulas, waste
  cost).
- `plugins/openai_responses/docs/development/usage-journal.md`: new record
  fields.
- `plugins/cost-tracking/README.md` and `docs/development/overview.md`:
  store columns, status bar fields, `write billed:` label.

### Task checklist

- [x] Accounting module (`cache_accounting.py`, 10 unit tests)
- [x] Usage extension + footer + journal (metadata, projection, journal
  fields, footer elements, alias)
- [x] Cost tracking (store columns + migration, session totals, status bar)
- [x] Cost reconstruction (row columns, `cache_tables`, `waste_cost`, CSV
  outputs, per-model printout)
- [x] Stats script + per-model report (5 tests on a synthetic log)
- [x] OpenAI report generator and draft on the real log
- [x] Docs

### Requirement verification

- `test_openai_responses_cache_accounting_unit.py`: definitions, reset rule,
  the user's reference patterns (`- - a ab -`, 100 new tokens processed five
  times → 20 %), identity `uncached = write + waste` on randomized sequences.
- `test_openai_responses_usage_extension_unit.py`: per-message terms against
  the previous request, first-request reset, public projection, journal
  record, footer elements and the alias; `test_openai_responses_chatgpt_usage_journal_unit.py`:
  record fields and totals.
- `plugins/cost-tracking/tests`: schema migration, `session_totals`
  accounting sums, `cache_session_*` stamps across requests, status bar
  elements in every breakdown mode.
- `test_openai_responses_chatgpt_usage_cost_unit.py`: row terms, interleaved
  sessions, `cache_tables`, `waste_cost`, CSV columns.
- `test_openai_responses_cache_stats_script.py`: join/skip, reference
  patterns, outputs (CSV/markdown/report), window keeps baselines.
- Suites: `pytest plugins/openai_responses/tests -m "not integration"` 617
  passed; `pytest plugins/cost-tracking/tests` 73 passed;
  `pytest application/python/tests -m "not integration and not docker"` 673
  passed, 1 skipped; `ruff` and `black` clean on changed files; `pyright`
  reports no new findings on changed files.

### Additional implementation verification

- Real-data runs: `cache_stats.py --since 2026-12-04` → 574 requests, input
  132.3M, cached 55.7M, cache write 3.8M, waste 72.7M, efficiency 5 %,
  amplification 20.2×; whole debug log (1,185 requests) → efficiency 6 %,
  16.5×, waste cost ≈ $310 API-equivalent; journal reconstruction
  (58,098 requests since 2026-09-19) → gpt-5.6-sol 2.72B waste tokens
  ($9,788), gpt-6.1-sol 876M ($1,665), gpt-6.2-sol 366M ($696).

## Implementation Notes

- The user scoped the plan down before approval: no miss classification or
  shard inference in the report, only the collected numbers; waste is not
  shown per message (derivable as uncached − cache write); session totals show
  write, waste and efficiency only.
- Reset semantics changed during implementation: originally "terms undefined
  on reset", now "uncached counts as cache write, waste 0, cacheable None" so
  the identity holds and session efficiency is defined for fresh sessions.
- Cache write is derived from the identity (`uncached − waste`) so it also
  holds when the backend served more than the previous input from the cache
  (shared prefixes).
- Correction applied after the first implementation: "cache write" is one
  displayed field (`usage_cache_write_effective` + `_source`): the backend
  `cache_write_tokens` when positive (the ChatGPT backend reports 0),
  otherwise `usage_new_tokens`. The footer field keys `new_tokens` and
  `cache_write` merged (`new_tokens` is an alias); the interim `write billed:`
  label was dropped everywhere. The store sums the same rule into
  `write_tokens` for `cache_session_write_tokens`; efficiency stays
  Σnew/Σuncached.
- The cost-tracking session totals come from the SQLite store (not from the
  native items) like the cost totals, so they survive compaction; older rows
  without terms count as "no data" (`accounted_requests`).
- `summarize_request_debug_log` was left untouched; a public
  `iter_request_debug_rows` generator and `resolve_request_debug_log_path`
  were added next to it for the stats script.

## Completion Notes

- Outcome: all requirements delivered; reports generated from the real data
  for review at `tmp/cache-stats/` (Dec 4 and whole log, including
  `openai_prompt_cache_report.md`) and `tmp/cache-out/` (journal
  reconstruction with `cache_sessions/models/days.csv`).
- Verification: see Requirement verification; no test regressions.
- Findings: the accounting confirms the hit-rate picture with a single
  number — each new token is processed ~13–46× per session (median ~17×) on
  the ChatGPT endpoint; the two 370k–417k sessions (`d5227881`, `4ba86594`)
  sit at 2 % efficiency.
- Not done / deferred: the OpenAI report text is a generated draft for the
  user's review; the running app must be restarted to load the new extension
  code (journal fields and footer/status bar appear only afterwards; the
  reconstruction script covers historical journal rows regardless).
- Committed as `dda46951` (Add prompt-cache accounting and reports).

## Post-completion follow-up

- Report layout (requested after the first commit): the OpenAI report carries
  no per-session data; the example lists the first `--example-rows` (default
  20) requests of the session with the most waste (`time, gap, input, cached,
  new`); a "How to read the tables" paragraph, a 100 %-efficiency example in
  familiar terms (input / new input / cached tokens) and a "Details" block
  with the exact formulas; tables show only the six values.
  `cache_requests.csv` carries `timestamp_utc` / `timestamp_local`.
- 30-minute TTL rule (approved and implemented): baseline 0 when more than
  `ttl_minutes` (default 30) passed since the previous request;
  `cache_accounting(gap_seconds=, ttl_minutes=)`,
  `annotate_sequence(timestamp_field=, ttl_minutes=)`, wired through
  `build_request_rows(cache_ttl_minutes=)` / `--cache-ttl-minutes`,
  `cache_stats.py --ttl-minutes`, and the usage extension (new
  `usage_timestamp` stamp; items without a stamp never reset on time).
  Effect on Dec 4 data: waste 72.7M → 70.1M, new 3.8M → 6.4M, efficiency
  5 % → 8 %.
- Derivation order (approved and implemented): `new = input − max(baseline,
  cached)`, `waste = input − new − cached`, `uncached = input − cached`
  (stored derived value), `efficiency = new / uncached`; `cacheable_tokens`
  removed from metadata, journal, CSVs and docs; waste is never negative
  (the reset-with-cached case yields new = uncached, waste = 0).
- Earlier periods from the usage journal (approved and implemented): the
  journal carries the backend's `cached_tokens` on every record since
  2026-09-19 (session ids 97–100 %), so the same accounting runs for any
  window; prefix stability is not verified by content for those rows (no
  debug log before Dec 2). Shared renderer
  `openai_responses_plugins/cache_report.py` (six-value tables, how-to-read,
  example, details, `render_stats`, `render_openai_report`, `period_table`,
  `change_step_rows`, `journal_basis`, `parse_period_args`, `slugify`).
  `reconstruct_chatgpt_api_equivalent_usage.py` writes
  `<period>.cache_{sessions,models,days,totals}.csv` and
  `<period>.cache_stats.md` per `--period` (rows accounted over the whole
  journal, then cut) plus a whole-journal `cache_stats.md`;
  `cache_stats.py --period NAME=FROM=TO` adds `cache_periods.csv` and the
  "Earlier periods (usage journal)" section (per-model session coverage:
  multi-request sessions with ≥10k input that received cached tokens at
  least once), `--client-change DATETIME=DESCRIPTION` the six values for the
  hours before/after a dated client change and the cached-share step.
  Periods are the user's plan windows (`p2_window_0924_1024`, `p2_pro_200`,
  `p3_plus_20`, `p4a_pre_fastmode`, `p4b_fastmode_config`, `p4c_post_fix`,
  `last24h`) from `~/.crystal/usage-reports/tools/run_all.sh`, recovered
  from this session's snapshots. Findings: gpt-5.6-sol 9 % efficiency in
  9/24–10/24 (60 % cached), gpt-6.1-sol 7 %, gpt-6.2-sol/astra 8 % in
  11/16–11/25; session coverage gpt-5.6-sol 181 of 184 vs gpt-6.2-sol 27 of
  120; the Dec 2 change (developer message in the input instead of
  `instructions`) moved gpt-6.1-sol's cached share 44 % → 66 %.
- Commits so far: `dda46951` (accounting and reports), `f1f44df0` (TTL rule
  and report layout), `65d301d5` (waste derived from new tokens),
  `88757403` (earlier-period comparison from the journal, shared
  `cache_report.py`).
- Evidence report published, generator removed from the plugin (2026-12-05,
  uncommitted at the time of writing): the OpenAI-facing report is a one-off
  — API-only wording (no tooling, paths, period names, session ids or
  client history; "The problem" states the measured facts instead of
  questions; no client-change section). Its generator lives as a frozen
  copy under `tmp/openai-cache-report/`; `render_openai_report` and
  `--report` are gone from `cache_report.py` / `cache_stats.py` (generic
  statistics and `cache_periods.csv` remain). The report is published as
  `docs/report.md` in `ferenci84/prompt-cache-lab` (private) together with
  the content-free request records (`docs/evidence/`), the standalone
  accounting tool and a Crystal Lattice benchmark (`benchmark/`, config
  `crystal-config.json`, plan with gpt-5.6/6.1/6.2-sol, astra, fast-mode
  variants and glm-5.3-flash on z.ai) pinned to Crystal Lattice
  `887574031ce6`.
- Benchmark smoke runs (2026-12-05, `runs/smoke-62-56*` in
  prompt-cache-lab, 2 variants × 21 requests, 1k + 20 × 1k, 15 s gap,
  interleaved per model, two runs): gpt-6.2-sol served **0 of 289,340**
  expected cached tokens (0 % on every round); gpt-5.6-sol served 65 % of
  them, cached > 0 on 16 of 21 rounds, in multiples of 128 tokens. The
  report's pattern reproduces in a controlled session.
- Session-creation overrides fix (Crystal Lattice, uncommitted at the time
  of writing): a headless run whose agent has no `model` failed at session
  creation ("model is required") because `create_session`/`create_session_ephemeral`
  built the core from the base config only and the save-preparation
  lifecycle re-initialized plugins without the request overrides.
  `create_session`/`create_session_ephemeral`/`save_session` now accept
  `overrides`, `LocalAgentRuntime.run` passes the run's overrides to the
  session it creates, and the request path passes them to its saves
  (`request_execution`, checkpoint reconcile). Overrides stay
  request-scoped (not stored). Tests: core `create_session_applies_request_overrides_without_storing_them`,
  application `test_run_supplies_its_overrides_to_the_session_it_creates`;
  suites 657 (core) and 679 (application) passed. Docs:
  `headless-agent-runs.md`, openai_responses README (`model` entry).
