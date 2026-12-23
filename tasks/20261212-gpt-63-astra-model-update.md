# GPT-6.3 Astra Model Update

Complete the December 2026 model update: import the new upstream flagship
(`gpt-6.3-astra`), refresh the model and pricing snapshots, verify the new
`persistent` reasoning effort and Pro-mode eligibility, update the default and
personal configs, and run the verification slices.

Runbook: `plugins/openai_responses/docs/development/model-update.md`. Every
step below ends by updating that runbook page with what was done and anything
the next update needs to know.

## Requirements checklist

- [x] Checked-in Codex models snapshot contains `gpt-6.3-astra` with the current upstream name/description, plus the refreshed `gpt-6.2-astra` description.
- [x] Checked-in pricing snapshot contains `gpt-6.3-astra` with real snake-case service-tier keys.
- [x] Dated `20261211` instruction files exist for `gpt-6.3-astra` (template, default, empty variables, persistent-instructions provenance copy) with byte-identical reference copies; a `codex_developer_messages` row is added; all previous version files are untouched.
- [x] Reasoning-effort options for `gpt-6.3-astra` come from the catalog (`low`..`max`); `ultra` and `persistent` stay client-side-only and are never sent.
- [x] Pro-mode eligibility for `gpt-6.3-astra` is verified against the hosted API; the eligibility pattern and docs reflect the verified result.
- [x] Default configs default to `gpt-6.3-astra` (owner decision, 2026-12-12).
- [x] Personal config (`~/.crystal/config.json`) is migrated: `gpt-6.3-astra` row and assets, and the `codex-openai` agent set to `gpt-6.1-sol` with `reasoning_effort: "high"` (owner decision, 2026-12-12).
- [x] Verification runs the plugin and application suites plus the hosted-API and ChatGPT saved-login slices; credential-gated skips are reported as not run with exact reasons.
- [x] Each completed step updates `docs/development/model-update.md` with findings.

## Investigation findings (2026-12-12)

- Upstream `openai/codex` `origin/main` at
  `640a5d9e2442628656617620ff45059c2c2aacc2` (2026-12-12). Local `../codex`
  checkout fetched; branch not moved.
- `gpt-6.3-astra` introduced by `219674a394f68f29af6b2a10225c5bd176c9b74c`
  (2026-12-11, #67276 "Add GPT-6.3 Astra to the Codex model catalogs") — the
  only `codex-rs/models-manager/models.json` commit since our snapshot commit
  `586bd4b891`. Display name `GPT-6.3-Astra`, `visibility: "list"`,
  `priority: 1` (upstream's new default / flagship), "Our most capable and
  intuitive model.", 272000 context window, `input_modalities` text/image/audio,
  `additional_speed_tiers: ["fast"]`, no `default_service_tier`.
- Reasoning levels: `low, medium, high, xhigh, max, ultra, persistent`, default
  `low`. `persistent` is new upstream; both it and `ultra` are already in
  `_CODEX_ONLY_EFFORTS` (`openai_responses_codex_models.py`), so the offered
  set is `low..max`.
- What `persistent` means upstream: `FeatureFlags::persistent_execution_enabled`
  is literally `reasoning_effort == Some(ReasoningEffort::Persistent)`
  (`codex-rs/features/src/lib.rs`). It is the switch for Codex "persistent
  mode": when active, `PersistentModeState` injects the catalog's
  `model_messages.persistent_instructions` as a separate `developer`-role
  contextual fragment wrapped in `<persistent_mode>` markers
  (`codex-rs/core/src/session/world_state.rs`,
  `codex-rs/core/src/context/world_state/persistent_mode.rs`). It is never part
  of the base developer message. Toggling the mode on sends the block (with a
  replacement notice if it changed), toggling it off sends a removal notice.
  It also substitutes `{{ approval_request_channel }}` and
  `{{ async_message_tool }}`. This repo keeps the block as a provenance copy
  only and does not wire it in (we do not send the `persistent` effort).
- Instruction template: 18141 chars, sha256
  `6e6fec53f8…` — new content (differs from the GPT-6.2 template, 25933 chars,
  and `gpt-6-astra`, 21175 chars). Placeholders `{{connector_id}}` and
  `{{plugin_id}}` (both rendered literally upstream; `{{plugin_id}}` had
  shipped in the 2026-11-17 GPT-6/6.1 templates without being documented in
  our codex README). `instructions_variables: null`.
- `model_messages.persistent_instructions`: present, 5472 chars — distinct
  from the shared 5737-char block the other GPT-6/6.1 models carry.
- Template drift: none. All seven GPT-6/6.1/6.2 templates and persistent blocks
  hash-match our newest `20261117` files.
- Other snapshot changes: `gpt-6.2-astra` description becomes "Previous
  generation model for complex coding and professional work."; priorities
  reshuffled (`gpt-6.2-sol` 2, `gpt-6.2-astra` 3, `gpt-6.1-terra` 4,
  `gpt-6.1-sol` 5, `gpt-6-astra` 6, `gpt-6-sol` 7, `gpt-6-luna` 8). No
  retirements.
- Pro mode: `_PRO_REASONING_MODEL_PATTERN`
  (`openai_responses_reasoning_extension.py:38`) enumerates families and does
  not match `gpt-6.3-astra`, so `reasoning_mode: "pro"` would be silently
  dropped until the pattern is extended. `_REASONING_CONTEXT_MODEL_PATTERN` is
  structural and already covers `gpt-6.3-astra`. The personal config's
  `openai_responses_model_variants` mixin uses the same structural regex.
- Pricing: owner reports `gpt-6.3-astra` is already listed on
  `https://developers.openai.com/api/docs/pricing` (re-verified in Step 2).
- Personal config: `~/.crystal/config.json` is a standalone config with its own
  `mixins.codex_developer_message` rows and a `~/.crystal/codex/` asset copy
  (the `${file:${env:CONFIG_DIR}/codex/...}` rows resolve against
  `CONFIG_DIR=~/.crystal`). Bootstrap does not add new model directories to an
  existing config dir, so the migration is manual (as with
  `config.json.bak-20261125-port-gpt62`).

## Decisions (owner, 2026-12-12)

- Default-config model: `gpt-6.3-astra` (both `config.json` and
  `embedded-ios/config.json`).
- Personal config: `codex-openai` agent on `gpt-6.1-sol`, `reasoning_effort:
  "high"`; migrate the personal config in the same change.
- Pro mode: verify against the hosted API and enable only if accepted.

## Execution plan

Status: Approved (2026-12-12)

Step 1 — Refresh the models catalog snapshot. Run
`python plugins/openai_responses/scripts/refresh_openai_responses_models.py`
(expect `+gpt-6.3-astra`, one description change, no retires). Replace the
November per-release snapshot test with a December one. Run
`pytest plugins/openai_responses/tests/test_openai_responses_codex_models_unit.py -q`.

Step 2 — Refresh the pricing snapshot. Run
`python plugins/openai_responses/scripts/refresh_openai_responses_pricing.py`;
confirm `gpt-6.3-astra` is present with real snake-case tier keys. Run
`pytest plugins/openai_responses/tests/test_openai_responses_pricing_unit.py -q`.

Step 3 — Drift check. Completed during investigation (no drift); recorded above.

Step 4 — Import dated instruction templates. Create
`default_config/codex/gpt-6.3-astra/` with `20261211` files
(`instructions_default`, raw template, empty variables object, persistent
block) plus byte-identical reference copies under
`system_messages/reference/default-system-instructions/codex/gpt-6.3-astra/`.
Add the `codex_developer_messages` row. New selection test
`application/python/tests/test_default_config_codex_gpt63_astra_instruction_selection.py`.
Update `default_config/codex/README.md`.

Step 5 — Capabilities. Add `gpt-6.3-astra` to the reasoning-extension effort
tests; assert `ultra`/`persistent` are not offered. Verify Pro mode with a
hosted request; extend `_PRO_REASONING_MODEL_PATTERN` and
`reasoning-controls.md` only if accepted.

Step 6 — Default configs. `codex-openai` agent (`config.json`) and the three
embedded model sites move to `gpt-6.3-astra`; update the default-config tests.

Step 7 — Personal config migration. Back up `~/.crystal/config.json`, copy the
`gpt-6.3-astra` asset directory to `~/.crystal/codex/`, add the row to the
personal `codex_developer_message` mixin, set `codex-openai` to `gpt-6.1-sol`
(effort already `high`).

Step 8 — Verification and close-out. Plugin and application suites, hosted-API
slice, ChatGPT saved-login slice, `ruff`/`black` on touched files; runbook
close-out and completion notes.

### Documentation

- `plugins/openai_responses/docs/development/model-update.md` (after every step)
- `application/python/agent_terminal_app/default_config/codex/README.md` (Step 4)
- `plugins/openai_responses/docs/development/reasoning-controls.md` (Step 5, if
  Pro eligibility changes)

### Task checklist

- [x] Step 1: models snapshot refresh + December release test
- [x] Step 2: pricing snapshot refresh
- [x] Step 3: drift check (no drift)
- [x] Step 4: dated instruction import + config row + selection test + codex README
- [x] Step 5: capability tests + Pro-mode verification
- [x] Step 6: default configs
- [x] Step 7: personal config migration
- [x] Step 8: verification, lint, runbook close-out, completion notes

## Implementation Notes

- Import commit used: `640a5d9e2442628656617620ff45059c2c2aacc2` (2026-12-12
  `origin/main`); the model and template were introduced 2026-12-11 by
  `219674a394f68f29af6b2a10225c5bd176c9b74c` (#67276), so the dated files
  carry `20261211`. Template sha256
  `6e6fec53f844610a8e2283eb363f6796ac96ae04a6ac9cdbaab04edc1b968655`
  (18141 chars); persistent block sha256
  `f13237bcc5af66c6bd936b34c06238ff5e984139a71b9fc16f19a104a93af829`
  (5472 chars, model-specific); variables `{}`.
- Models snapshot: `+gpt-6.3-astra`, `gpt-6.2-astra` description reworded, no
  retires. The November release test was replaced by
  `test_december_2026_release_snapshot_contains_gpt_63_astra`.
- Pricing snapshot: `+gpt-6.3-astra` (`standard`/`fast`/`batch`; input 8,
  cached 0.4, cache-write 10, output 40 per 1M); GPT-6.2 models gained a plain
  `ultrafast` key (equal to the promotion price) next to `ultrafast_list` /
  `ultrafast_promotion`; `gpt-5.6-sol` had a real increase (input 4→5,
  output 20→30). Recorded in runbook section 2.
- Pro mode: the public API rejects `reasoning.mode: "pro"` for
  `gpt-6.3-astra` (HTTP 400 `unsupported_value`, param `reasoning.mode`,
  verified 2026-12-12 with a raw request; the baseline request succeeds and
  reports `mode: standard`, `context: all_turns`). `_PRO_REASONING_MODEL_PATTERN`
  is therefore unchanged; the result is pinned by a unit test and the hosted
  probe `test_openai_responses_reasoning_mode_pro_gpt_63_astra_rejected_real_api`,
  and documented in `reasoning-controls.md`.
- Product fix found by the new test: `initialize_request` only stripped a
  saved raw `request_options.reasoning.effort` equal to the literal
  `"ultra"`, so a saved raw `"persistent"` effort would have been forwarded.
  `_CODEX_ONLY_EFFORTS` became the public `CODEX_ONLY_EFFORTS` and the strip
  now applies to every Codex-only mode (guarded for non-string values).
- `{{plugin_id}}` is not new upstream: it already shipped in the 2026-11-17
  GPT-6/6.1 templates; it was missing from the codex README placeholder list,
  which now records it.
- Default configs: `codex-openai` agent and all three embedded model sites
  (reviewer profile + provider, openai profile) now use `gpt-6.3-astra`.
  Consumers updated: `test_default_config_effective_agent_configs.py`,
  `test_embedded_ios_default_config.py`, and the mobile runtime python tests
  (reviewer model assertions), which the previous runbook did not list.
- Personal config: backup `~/.crystal/config.json.bak-20261212-port-gpt63`;
  `~/.crystal/codex/gpt-6.3-astra/` created from the maintained assets and the
  codex README copy re-synced; two textual edits only (new `gpt-6.3-astra`
  row; `codex-openai` model `gpt-6.2-sol` → `gpt-6.1-sol`, effort already
  `high`). Verified through the real loader: the `gpt-6.1-sol` and
  `gpt-6.3-astra` selections equal the on-disk `~/.crystal/codex` files; the
  32 placeholder resolution errors are identical before/after (unrelated env
  references). The personal `.*` fallback row (→ `gpt-6.2-sol` instructions)
  was left as is.
## Completion Notes

Completed 2026-12-12. All eight steps executed; every requirement has
evidence.

Outcome:

- Model catalog snapshot refreshed at `640a5d9e24` (+`gpt-6.3-astra`,
  `gpt-6.2-astra` description reworded, no retires).
- Pricing snapshot refreshed: `gpt-6.3-astra` priced (`standard`/`fast`/
  `batch`); GPT-6.2 models gained a plain `ultrafast` key; `gpt-5.6-sol`
  price increase recorded.
- Dated `20261211` instruction files imported for `gpt-6.3-astra` (template,
  default, empty variables, model-specific persistent block) with reference
  copies; `codex_developer_messages` row added; codex README updated.
- Reasoning: effort options for `gpt-6.3-astra` come from the catalog
  (`low..max`); `ultra` and `persistent` are never offered or forwarded.
  Product fix: saved raw Codex-only efforts are now all stripped from
  `request_options` (previously only the literal `ultra`).
- Pro mode verified as rejected by the API for `gpt-6.3-astra` (400
  `unsupported_value`); pattern unchanged; unit test + hosted probe pin it.
- Default model set to `gpt-6.3-astra` in `config.json` (`codex-openai`)
  and the three `embedded-ios/config.json` sites; consumer tests updated.
- Personal config migrated (backup `config.json.bak-20261212-port-gpt63`):
  `gpt-6.3-astra` row + assets; `codex-openai` on `gpt-6.1-sol` with
  `reasoning_effort: "high"`.

Requirement evidence:

- Snapshot content: `test_december_2026_release_snapshot_contains_gpt_63_astra`
  + structural snapshot tests (22 codex-models unit tests pass).
- Pricing: structural pricing snapshot tests (39 pass); the cross-file
  invariant is satisfied (`gpt-6.3-astra` has a pricing entry).
- Instructions: 14 new selection tests
  (`test_default_config_codex_gpt63_astra_instruction_selection.py`) plus the
  retained suites; live ChatGPT round trip for the `20261211` instructions on
  the default WebSocket transport with the outbound `instructions` asserted
  byte-for-byte through the request debug log (2 passed), distinct from every
  earlier family member.
- Reasoning: `test_get_ui_elements_uses_model_efforts_and_informational_default[gpt-6.3-astra]`,
  `test_saved_ultra_is_never_forwarded[gpt-6.3-astra]`,
  `test_saved_persistent_is_never_forwarded`,
  `test_gpt_63_astra_offers_context_and_effort_but_not_pro_mode` (120
  reasoning/codex-models unit tests pass).
- Hosted API: `test_openai_responses_gpt_63_astra_effort_and_context_real_api`
  (effort `high` + context `all_turns` recorded on the wire, no `mode`) and
  `test_openai_responses_reasoning_mode_pro_gpt_63_astra_rejected_real_api`
  (2 passed).
- Configs: `test_default_config_effective_agent_configs.py`,
  `test_embedded_ios_default_config.py`, mobile reviewer runtime tests.

Verification performed:

- Plugin suite: 711 passed, 117 deselected (no collection failure;
  `cost-tracking` is installed in this venv).
- Application suite: 696 passed, 1 skipped (Ollama-gated
  `test_agent_terminal_app_server*.py` — "ollama is not installed"), run
  sequentially. A first run concurrent with the plugin suite had one
  load-induced PTY timing failure
  (`test_terminal_progress_pty.py::test_progress_toolbar_redraws_for_request_llm_and_tool_phases`);
  it passes alone and in the sequential full run.
- Hosted-API slice (`integration and api and not slow_integration and
  openai`), excluding the 22 files that pin retired models: 15 passed, 9
  failed, 14 skipped (the skips are saved-login tests without the state dir;
  covered by the saved-login run). All 9 failures are pre-existing and
  unrelated to this change: 2 use `gpt-5-mini` (404 deprecated), 1 is the
  stale `ultra` wire test (also fails on the pre-change extension, verified
  by running the HEAD sources), 6 are saved-login HTTP-recorder tests that
  see no request on the default WebSocket transport.
- ChatGPT saved-login slice (plugin, `CHATGPT_TEST_STATE_DIR="$HOME/.crystal"`):
  12 passed, 12 failed; all 12 failures are the HTTP-recorder/WebSocket
  mismatch ("expected at least one recorded request" while the request
  succeeds), pre-existing since `ccf8cda4` (2026-12-06). Application
  saved-login slice: 7 passed (2 new + 5 selection-only), 5 failed with the
  same recorder mismatch (the per-model round-trip tests for gpt-5.6,
  gpt-6-sol, gpt-6-astra, gpt-6.1-sol, gpt-6.2-sol). Credentials valid
  through 2026-12-15; no tokens printed.
- `ruff check` and `black` clean on all touched Python files.

Not run / deferred (pre-existing, reported for follow-up):

- 84 hosted tests in 22 plugin files depend on `gpt-5`, `gpt-5-mini`, or
  `gpt-5-nano`, which the API key no longer serves (`GET /v1/models` lists
  neither; a probe returns `404 model_not_found` "has been deprecated").
  They need a migration to a served small model; `config.json` also still
  uses `openai/gpt-5-mini` for `generate_title_settings_overrides` and
  `gpt-5` / `gpt-5.4-mini` for some demo agents.
- The saved-login tests that observe requests through the HTTP SDK recorder
  (12 plugin + 5 application) need the request-debug-log conversion used by
  the new gpt-6.3-astra test.
- The embedded reviewer profile/provider point at the DPS proxy
  (`ireland-s1.dynamicprogrammingsolutions.com:3443`) and now default to
  `gpt-6.3-astra`; whether that proxy serves the model was not verified.
- `docs_site` regeneration of the default-config reference page happens at
  site preparation; nothing to run here.

Deviations from the plan: none. Two plan refinements were learned during
execution and are recorded in the runbook: the hosted slice has to exclude
retired-model tests, and the new live instruction test observes the request
through the request debug log instead of the HTTP recorder.