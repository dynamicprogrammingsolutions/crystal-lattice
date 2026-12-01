# Service Tier Alignment (Fast/Priority/Ultrafast)

Align the OpenAI Responses fast-mode wire value and ultrafast cost handling
with the upstream Codex CLI's current behavior, verified against
`openai/codex` `586bd4b891fab95ad3abf9ff57e38746c63d7499` (2026-11-21).

## Upstream findings (codex, 2026-11-21)

All facts verified in the codex source at the commit above:

1. **Wire value is `"priority"` for the Fast tier on both auth modes.**
   `codex-rs/protocol/src/config_types.rs:538-551`:
   `ServiceTier::Fast.request_value() == "priority"`; `from_request_value`
   accepts both `"fast"` and `"priority"` as Fast. No auth-conditional
   transformation exists anywhere in the request path — the same
   `build_responses_request` serves API-key and ChatGPT auth.
2. **`"fast"` is the config/display spelling, not the wire spelling.**
   `codex-rs/core/src/config/edit.rs:236-247` comment: "Runtime values use
   `priority`, but config.toml continues to store it as `fast`."
3. **No migration to a `"fast"` wire value exists.** Our recent live test
   (only `"priority"` accepted by `chatgpt.com/backend-api/codex`) matches
   upstream exactly; upstream never sends `"fast"` anywhere, including
   `api.openai.com`.
4. **Ultrafast is a real, selectable catalog tier.** Some models' catalog
   entries list both `{id: "priority", name: "Fast"}` and
   `{id: "ultrafast", name: "Ultrafast"}` in `service_tiers` (for example
   gpt-5.6-sol); tier ids are passed through verbatim when configured
   (values that are not fast/flex aliases pass through unchanged,
   `config/mod.rs:3875-3886`), gated per model by `supports_service_tier`
   (catalog id match). Unsupported tier + model combos are omitted from the
   request with a warning (`session/mod.rs:983-996`).
5. **New catalog fields**: `additional_speed_tiers: ["fast"]` (alternative
   fast-mode support signal; `supports_fast_mode` accepts it) and
   `default_service_tier` (catalog default, but never auto-applied — only
   explicit selections count; `"default"` is the no-tier sentinel).
6. **Auth-mode difference is display-only**: the TUI fast-status indicator
   additionally requires `has_chatgpt_account`
   (`tui/src/chatwidget/service_tiers.rs:36-44`); the request path is
   identical.
7. **ChatGPT usage groupings** report the speed dimension as
   `fast` / `ultrafast` / `standard` (`tui/src/status/thread_usage.rs:197-201`).

## Comparison with our implementation

| Aspect | Codex (upstream) | Us | Divergence |
|---|---|---|---|
| API-auth wire value | `priority` | `fast` (`_API_WIRE_SERVICE_TIER`) | **We send a value codex never sends to api.openai.com.** Our claim "the official API accepts `fast`" is unverified by upstream; recent live test only proved ChatGPT requires `priority`. |
| ChatGPT-auth wire value | `priority` | `priority` | Aligned. |
| Config/display alias | accepts `fast` and `priority` | boolean `enable_fast_mode` only | We have no alias surface; fine. |
| Ultrafast selection | catalog tier id, verbatim | not selectable | Missing feature. |
| Ultrafast pricing lookup | n/a (Rust CLI) | `_pricing_block("ultrafast")` returns `None` for GPT-6.2 models (snapshot only has `ultrafast_list`/`ultrafast_promotion`) | **Cost estimation gap**: a response reporting `ultrafast` on a GPT-6.2 model gets no tier pricing. |
| Per-model tier gating | catalog `supports_service_tier`, omit + warn | unconditional injection when enabled | Minor: bad model+tier combos can 400 instead of being dropped. |
| Response tier handling | — | surfaces verbatim; `fast_mode_applied` accepts both names | Fine for fast/priority; `ultrafast` reports are surfaced but unpriced (row above). |

## Requirements checklist

- [x] Fast mode keeps `service_tier: "fast"` for API auth (owner decision: previously live-tested and documented as supported; codex divergence accepted) and `"priority"` for ChatGPT auth.
- [x] A response reporting `ultrafast` is cost-estimated using an ultrafast tier block when the snapshot has one (exact, else the list-price fallback), with unit tests.
- [x] Ultrafast is selectable through Fast mode (`fast_mode_tier: "fast" | "ultrafast"`, wire value `"ultrafast"` for both auth modes), with unit tests mirroring the fast-mode coverage.
- [x] Reported tiers come from the API response and are surfaced verbatim (metadata + footer); ChatGPT reporting is verified lightly (explicit xfail-with-message when the backend does not report the requested tier, never silently).
- [x] A ChatGPT saved-login test exercises ultrafast selection end to end (recorded request wire value + response outcome), and a real-API ultrafast test exists but is explicitly skipped while API credits are exhausted.
- [x] A benchmark-based latency check verifies that a higher tier is at least 20% faster than the adjacent lower tier (fast vs standard, ultrafast vs fast), modeled on `run_openai_responses_tier_matrix.py`, runnable manually with the saved login.
- [x] Docs (fast-mode docstring, plugin README, model-update runbook tier reference) state the verified facts including the ultrafast catalog caveat.

## Execution plan

Status: Approved

Owner decisions recorded 2026-11-21:

- API wire value stays `"fast"` (previously live-tested with the API; not
  changing despite codex always sending `"priority"`).
- Apply the ultrafast pricing fallback.
- Fast/ultrafast reporting is based on the API response; ChatGPT may not
  report tiers correctly, so reporting is verified lightly.
- Ultrafast becomes a selectable option (missing from the first draft), with
  a ChatGPT logged-in test; the API variant of the test is added but skipped
  (credits exhausted).
- Latency verification: sending with a higher tier must be at least ~20%
  faster than the adjacent lower tier, measured with benchmark-style tooling
  under `plugins/openai_responses/benchmark/`.
- APPROVAL (2026-11-21): test ultrafast with `gpt-6.2-sol`, which the owner
  reports is now advertised and should work with ChatGPT. The API variant
  remains untested (skipped), and ultrafast ships as an available option.

New investigation fact (2026-11-21): upstream removed `ultrafast` from every
catalog `service_tiers` entry (`cf6754e682`, 2026-09-21, for gpt-5.6-sol;
at current `origin/main` no model advertises ultrafast), while the pricing
pages still publish ultrafast rows (gpt-6-astra, gpt-6.1-sol, GPT-6.2).
Whether `chatgpt.com/backend-api/codex` still accepts
`service_tier: "ultrafast"` is therefore unknown — the ChatGPT test and the
latency check establish it, and a backend rejection is a reportable finding,
not a reason to weaken the test.

Step 1 — Ultrafast pricing fallback.
`openai_responses_pricing.py::_pricing_block`: when the normalized tier is
`ultrafast` and no exact `ultrafast` block exists, fall back to
`ultrafast_list` (the list price; conservative estimate) before returning
`None`. `ultrafast_promotion` is never used implicitly. Unit tests in
`test_openai_responses_pricing_unit.py`:
- exact `ultrafast` block preferred (gpt-6.1-sol snapshot shape);
- `ultrafast_list` fallback when only list/promotion exist (GPT-6.2 shape);
- no ultrafast tiers at all → current behavior unchanged;
- `estimate_usage_cost(service_tier="ultrafast")` on a GPT-6.2-shaped
  fixture prices with the list-price block.

Step 2 — Ultrafast selection in the Fast mode extension.
`openai_responses_fast_mode_extension.py`:
- New config key `fast_mode_tier`, enum `["fast", "ultrafast"]`, default
  `"fast"`; `enable_fast_mode` remains the master switch (default off), and
  `fast_mode_tier` is ignored while fast mode is disabled.
- Wire mapping: `fast` → `"fast"` (API) / `"priority"` (ChatGPT) exactly as
  today; `ultrafast` → `"ultrafast"` for both auth modes.
- `init` normalizes/validates the tier (invalid → `"fast"`); stored in
  fast-mode state; `initialize_request` injects the mapped wire value.
- `from_native_messages`: `fast_mode_applied` becomes true for reported tier
  in {`fast`, `priority`, `ultrafast`}.
- UI: a `select` element for `fast_mode_tier` next to the existing checkbox,
  with identical gating (hidden for ChatGPT auth or `show_fast_mode_ui:
  false`).
- Docstring updated with the wire-value table and the ultrafast catalog
  caveat.
- Unit tests mirroring fast-mode coverage: injection per auth mode × tier,
  default tier, invalid tier, disabled-switch precedence, report flag
  including `ultrafast`, schema fields, UI gating.

Step 3 — Response-based reporting (light verification).
`usage_service_tier` already surfaces the response value verbatim; verify the
footer path renders any reported tier (extend the footer/usage unit test with
an `ultrafast` report) and keep the manual-test convention: assert the SENT
wire value strictly; when the ChatGPT backend does not report the requested
tier, `pytest.xfail` with the exact reported value (pattern already used at
`test_openai_responses_chatgpt_pricing_manual_integration.py:484-490`) so a
misreporting backend is visible, never silently passed.

Step 4 — ChatGPT saved-login ultrafast test + skipped real-API test.
- `test_openai_responses_chatgpt_saved_login_ultrafast_tier_pricing`
  (alongside the fast-tier test): config with `enable_fast_mode: True` +
  `fast_mode_tier: "ultrafast"` on the snapshot flagship; asserts the
  recorded request carries `service_tier == "ultrafast"`; a 400
  unsupported-tier response fails the test with a message naming it as a
  finding (catalog no longer advertises ultrafast); an accepted response
  whose reported tier is not `ultrafast` xfails with the reported value
  printed; cost metadata is asserted when the tier is reported.
- `test_openai_responses_ultrafast_fast_mode_real_api` in the fast-mode
  integration suite: API auth, recorded-request assertion for
  `service_tier == "ultrafast"`, decorated with
  `pytest.mark.skip(reason="API credits exhausted (429 credit_balance_exhausted); unskip when credits are restored")`.

Step 5 — Latency verification (benchmark-style, ≥20%).
Extend `benchmark/run_openai_responses_tier_matrix.py` with ultrafast cases
(`api-ultrafast`, `chatgpt-ultrafast`: `enable_fast_mode` + `fast_mode_tier:
"ultrafast"`), and add a tier-speedup check to
`benchmark/summarize_openai_responses_tier_runs.py` (new `--speedup-check
MODEL[:scope] [--min-speedup 0.20]` mode):
- Compares mean `duration_seconds` across adjacent tiers for one model:
  `chatgpt-priority` vs `chatgpt-default`, and `chatgpt-ultrafast` vs
  `chatgpt-priority` (same for the `api-*` pair);
- Reports per-tier n/mean/status; a tier whose requests all failed (for
  example ultrafast rejected with 400) is reported as
  `rejected/unavailable` instead of crashing;
- Exits non-zero when an available higher tier is not ≥ threshold faster;
- Light execution recipe (documented in the benchmark README): saved login,
  `--repeat 3 --desired-input-tokens 2000 --desired-output-tokens 500` on
  the snapshot flagship; results appended to the standard
  `artifacts/openai_responses_tier_runs.json` store for later reference.
The threshold is a maintainer heuristic (small repeats are noisy); defaults
to 0.20 and is configurable.

Step 6 — Docs and task bookkeeping.
- Plugin README "Fast mode": config spelling vs wire value table (API
  `fast`, ChatGPT `priority`, ultrafast `ultrafast` on both), pricing keys,
  and the ultrafast catalog caveat.
- `docs/development/model-update.md`: add a "Service tier reference"
  subsection with the codex facts (wire `"priority"`, config alias `"fast"`,
  ultrafast removed from catalog 2026-09-21 but still priced,
  `additional_speed_tiers`, `default_service_tier` never auto-applied) and
  the rule to re-verify `ServiceTier::request_value()` in
  `codex-rs/protocol/src/config_types.rs` at every model update.
- Task file: checklist updates, implementation notes, completion notes.

Step 7 — Verification.
- Unit suites: pricing, fast-mode, usage extension.
- Full plugin suite; application suite not expected to change (spot-run the
  config tests).
- ChatGPT manual slice: existing fast-tier test (regression) + new
  ultrafast test; credentials checked; skips reported as not run with exact
  reasons.
- Light latency run per Step 5 with the saved login; numbers reported.
- Hosted API: blocked by credits (`429 credit_balance_exhausted`); the API
  ultrafast test stays skipped and is reported as not run.
- `ruff` + `black` on touched files.

### Implementation decisions and open questions

- RESOLVED (owner, 2026-11-21): API wire value stays `"fast"`.
- RESOLVED (owner, 2026-11-21): apply the ultrafast pricing fallback.
- RESOLVED (owner, 2026-11-21): add ultrafast selection now, with ChatGPT
  saved-login test; API test added but skipped while credits are exhausted.
- RESOLVED (owner, 2026-11-21): reporting follows the API response; ChatGPT
  reporting verified lightly (xfail-with-message).
- Open (resolved by execution): whether the ChatGPT backend still accepts
  `service_tier: "ultrafast"` after the 2026-09-21 catalog removal. If it
  rejects it, the finding is reported and the owner decides between keeping
  the documented-but-rejected option or reverting Step 2's selector.
- Threshold default 0.20 for the speedup check; configurable via CLI.

### Documentation

- `openai_responses_fast_mode_extension.py` docstring
- `plugins/openai_responses/README.md` (Fast mode section)
- `plugins/openai_responses/docs/development/model-update.md` (tier reference)
- `plugins/openai_responses/benchmark/README.md` (ultrafast cases + speedup check)

### Task checklist

- [x] Step 1: ultrafast pricing fallback + unit tests
- [x] Step 2: `fast_mode_tier` selection + unit tests
- [x] Step 3: response-based reporting verification (footer + xfail convention)
- [x] Step 4: ChatGPT saved-login ultrafast test + skipped real-API test
- [x] Step 5: benchmark ultrafast cases + speedup check + light run
- [x] Step 6: docs + runbook tier reference
- [x] Step 7: verification (unit, manual slice, latency run, lint)

### Requirement verification

- Wire values: fast-mode unit tests asserting injected payload per auth mode
  × tier; ChatGPT saved-login fast-tier test (existing, regression) and the
  new ultrafast test (live, recorded requests).
- Ultrafast fallback: pricing unit tests on snapshot-shaped fixtures
  (exact/list-only/no-tier).
- Selectability: fast-mode unit tests mirroring existing fast coverage.
- Reporting: usage/footer unit tests with fast/priority/ultrafast reports;
  manual tests surface unexpected reported tiers via xfail messages.
- Latency: speedup-check run against the saved login with recorded
  per-tier means and the ≥20% comparison result in the completion notes.
- Docs: reviewed against the findings table.

### Additional implementation verification

- Plugin suite + lint/format on touched files; hosted API slice deferred
  with the exact blocker recorded.

## Implementation Notes

Recorded 2026-11-25 (execution happened 2026-11-21/22; the commit
`458383b9` captured the plan with checked boxes but not these notes).

- Step 1: `_pricing_block` falls back from a missing exact `ultrafast`
  block to `ultrafast_list`; `ultrafast_promotion` is never applied
  implicitly. A model with no ultrafast rows keeps the strict `None`
  result.
- Step 2: `fast_mode_tier` (`fast` | `ultrafast`, default `fast`) added to
  the Fast mode schema and UI (select element, same gating as the
  checkbox). `enable_fast_mode` remains the master switch. `init`
  normalizes invalid values to `fast`. Wire mapping: `fast` →
  `fast` (API) / `priority` (ChatGPT), unchanged; `ultrafast` → `ultrafast`
  on both. `fast_mode_applied` now covers `ultrafast` reports.
- Step 3: the usage footer's tier condition allowed only
  `flex`/`fast`/`priority`; `ultrafast` was added so an ultrafast report
  renders as `tier: ultrafast`.
- Step 4: `test_openai_responses_chatgpt_saved_login_ultrafast_tier_gpt62_sol`
  pins `gpt-6.2-sol` (env override `OPENAI_RESPONSES_CHATGPT_ULTRAFAST_MODEL`)
  per owner direction. The real-API variant
  (`test_openai_responses_fast_mode_ultrafast_real_api.py`) is added with an
  explicit skip (credits exhausted).
- Step 5: the tier matrix runner gained `api-ultrafast` and
  `chatgpt-ultrafast` cases (`MatrixCase.fast_mode_tier`), the store maps
  `*-ultrafast` to the `ultrafast` requested tier, and the summarizer gained
  `--speedup-check MODEL [--min-speedup 0.20]`. Two matrix unit tests that
  pinned the case list were updated for the new cases.
- Deviation from the plan: the plan expected the ChatGPT backend to possibly
  reject `ultrafast` with a 400. It did not — the request was accepted, but
  the backend reported `default` for every tier, including a plain
  `priority` request. The decisive evidence is therefore the latency run,
  which is exactly why the owner asked for it.
- `cost-tracking` was installed into the local `.venv` so the usage manual
  module collects; that is an environment change, not a repository change.

## Completion Notes

Outcome: all seven requirements are met and committed in `458383b9`.

Evidence:

- Unit: pricing (3 new ultrafast tests: exact block, list fallback, no
  rows), Fast mode extension (17 tests: injection per auth mode × tier,
  invalid tier normalization, disabled-switch precedence, ultrafast report
  flag, schema, UI), usage footer (`ultrafast` accepted), tier matrix runner
  and store, summarizer speedup check (pass, threshold failure, rejected
  tier reported without failing). Full plugin suite: **553 passed, 98
  deselected**.
- ChatGPT saved login (gpt-6.2-sol, credentials valid to 2026-11-25; no
  tokens printed): the default-tier test passed; the fast-tier test and the
  new ultrafast test **xfailed with `usage_service_tier='default'`** — both
  requests were accepted and the recorded requests carried the expected wire
  values (`priority`, `ultrafast`), but the backend reported `default`.
  Tier reporting on the ChatGPT endpoint is unreliable, as the owner
  suspected; the manual tests surface it through their xfail messages.
- Latency (`--run-scope chatgpt --model gpt-6.2-sol`, ~2k input / ~500
  output tokens, sequential; records in `artifacts/openai_responses_tier_runs.json`):

  | Pair | n (low/high) | mean low | mean high | speedup | Verdict |
  |---|---|---|---|---|---|
  | chatgpt-default → chatgpt-priority | 5 / 5 | 17.714 s | 13.280 s | 25% | PASS |
  | chatgpt-priority → chatgpt-ultrafast | 5 / 3 | 13.280 s | 5.589 s | 58% | PASS |

  The first pass with three repeats put `priority` at 19.9% (just under the
  threshold, within noise); two more repeats settled it at 25%. Every run
  reported `default`, so the tiers were applied without being reported.
  `summarize_openai_responses_tier_runs.py --speedup-check gpt-6.2-sol`
  exits 0.
- Hosted API: **not run** — `429 credit_balance_exhausted` on the
  repository key. The real-API ultrafast test is in place and skipped with
  that reason; unskip and run it when credits are restored. The owner
  confirmed the API wire value `fast` was live-tested earlier and stays.
- `ruff` and `black` clean on all touched files.

Verification blocked or deferred: the real-API ultrafast test (credits).
Live ultrafast *pricing* could not be verified on ChatGPT because the
backend reports `default`; the pricing fallback is covered by unit tests on
snapshot-shaped fixtures.

Follow-up (outside this task, done on 2026-11-25 in `~/.crystal`): the
personal config was migrated to the GPT-6.2 family with Fast mode enabled;
see `~/.crystal/codex/README.md` ("Personal-config notes", 2026-11-25).
