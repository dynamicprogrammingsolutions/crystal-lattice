# GPT-6.2 Family And November Template Drift Update

Complete the November 2026 model update: import the three new upstream models
(`gpt-6.1-terra`, `gpt-6.2-astra`, `gpt-6.2-sol`), refresh the drifted shared
instruction template, update configs and reasoning patterns, and apply the
runbook's cleanup steps so future releases need fewer edits.

Runbook: `plugins/openai_responses/docs/development/model-update.md`. Every
step below ends by updating that runbook page with what was done and anything
the next update needs to know.

## Requirements checklist

- [x] Checked-in Codex models snapshot contains `gpt-6.1-terra`, `gpt-6.2-astra`, and `gpt-6.2-sol` with current upstream names/descriptions.
- [x] Dated instruction template files exist for the four drifted models (current template dated `20261117`) and the three new models, with `codex_developer_messages` rows repointed and previous version files retained.
- [x] Reasoning-effort gating offers the real upstream effort set (`low`–`ultra`, default `low`) for the three new models.
- [x] Default configs reference the new models' instruction rows and default to `gpt-6.2-sol` (owner decision, 2026-11-21).
- [x] Snapshot-state tests and docs no longer hardcode the model lineup where a structural invariant or snapshot-derived expectation works.
- [x] The `ultrafast` pricing tier keys are normalized to real service-tier keys by a deliberate parser rule (or the artifact keys are explicitly accepted and documented).
- [x] Verification runs the plugin and application suites plus hosted-API and ChatGPT saved-login slices; credential-gated skips are reported as not run with exact reasons.
- [x] Each completed step updates `docs/development/model-update.md` with findings.

## Already completed (2026-11-21, before this task)

- Refresh scripts relocated from `plugins/openai_responses/benchmark/` to
  `plugins/openai_responses/scripts/`; references updated (conftest sys.path,
  benchmark README, model-discovery.md, cost-estimation.md, agent-creation.md,
  plugin README).
- Pricing snapshot refreshed via the relocated script
  (`fetched_at: 2026-11-21T18:30:56+00:00`): adds `gpt-6.1-terra`,
  `gpt-6.2-astra`, `gpt-6.2-sol`; existing prices unchanged; pricing unit
  tests pass (53).
- Runbook page created (`docs/development/model-update.md`), plugin-root
  `AGENTS.md` created, plugin README gained the "Model update maintenance"
  section with the recommended agent prompt, docs index updated.
- Upstream drift check completed (findings below).

## Investigation findings (2026-11-21)

- Upstream `openai/codex` `origin/main` at
  `586bd4b891fab95ad3abf9ff57e38746c63d7499` (2026-11-21). Local checkout
  fetched; branch not moved.
- New upstream models (all `visibility: "list"`, reasoning `low`..`ultra`,
  default `low`):
  - `gpt-6.1-terra` — model introduced 2026-10-26 (`126a0ee92ed2`, #57293);
    current template introduced 2026-11-17 (`6c0cee502d21`, #62106).
    "Efficient model that excels at visual understanding and computer use."
  - `gpt-6.2-astra` — introduced 2026-11-17 (`6c0cee502d21`). "Our most
    capable model for complex coding and professional work."
  - `gpt-6.2-sol` — introduced 2026-11-17 (`6c0cee502d21`). "Fast, go-to
    model for coding and everyday work." Upstream `priority: 1` (flagship).
- Template drift: all four existing GPT-6/6.1 models (`gpt-6-astra`,
  `gpt-6-sol`, `gpt-6-luna`, `gpt-6.1-sol`) share one ~28-line restructure
  introduced 2026-11-17 (`6c0cee502d21`): `# Apps (Connectors)` and
  `# Plugins` sections merged into `# Plugins and Apps`, plus skill-location
  wording changes. New dated files carry `20261117`.
- Pricing: new models published with `standard`/`fast`/`batch` (+`flex` for
  terra) tiers; `gpt-6-astra` and `gpt-6.1-sol` gained an `ultrafast` tier;
  GPT-6.2 models publish two ultrafast rows that the parser keys literally as
  `ultrafast list` / `ultrafast promotion` (artifact keys with spaces).
- `codex-auto-review` and the two hidden `gpt-daybreak-*-latest` models have
  upstream templates but no local instruction dirs; previous releases
  deliberately skipped them (metadata-only / hidden models). Decide whether to
  keep skipping and document that in the codex README.
- No upstream model retirements since the last snapshot
  (`ca466061d6`, 2026-10-02).

## Execution plan

Status: Approved (2026-11-21; owner resolved the default-model decision: `gpt-6.2-sol`)

Step 1 — Refresh the models catalog snapshot.
Run `python plugins/openai_responses/scripts/refresh_openai_responses_models.py`
(expect +3 models). Decide the fate of
`test_checked_in_codex_snapshot_lists_gpt_6_family_and_daybreak`: convert the
permanent assertions to structural invariants (sorted keys, required
id/name/description fields, `source_commit`/`fetched_at` present, `fetched_at`
fresh within N months), and keep any specific-ID assertion in this release's
own new test only. Run
`pytest plugins/openai_responses/tests/test_openai_responses_codex_models_unit.py -q`.
Update runbook section 1 with the structural-test conversion.

Step 2 — Import dated instruction templates.
Per `application/python/docs/development/agent-creation.md`: create
`gpt-6.1-terra/`, `gpt-6.2-astra/`, `gpt-6.2-sol/` dirs with dated `20261117`
template/default/persistent-instructions/variables files (variables objects
are empty post-2026-09-11; terra has no `apps` model_messages section,
GPT-6.2 models do — verify `{{connector_id}}` literal handling against the
template content). Add `20261117` drift files for the four existing models and
repoint their `codex_developer_messages` rows; keep all previous version
files. Record import commit (use `origin/main` at execution time), hashes, and
family notes in `default_config/codex/README.md`. Add/extend the model
selection unit tests under `application/python/tests/`. Update runbook
section 4.

Step 3 — Reasoning-effort patterns.
Add `gpt-6.1-terra`, `gpt-6.2-astra`, `gpt-6.2-sol` patterns
(`low`..`ultra`) to `_MODEL_REASONING_EFFORT_PATTERNS` in
`openai_responses_reasoning_extension.py`; confirm Pro-mode and
reasoning-context gating picks them up (the effort-tuple set already matches
`_GPT_5_6_REASONING_EFFORTS`; verify naming/comment updates). Check upstream
publishes no bare `gpt-6.2`/`gpt-6.1` alias (expect not; keep the
no-bare-alias policy). Update reasoning extension unit tests. Update runbook
section 5.

Step 4 — Default configs.
Add `codex_developer_messages` rows and model-list entries for the three new
models in `application/python/agent_terminal_app/default_config/config.json`
and `embedded-ios/config.json`. Decide the default-model bump explicitly
(`gpt-6.2-sol` is upstream's flagship; current default is `gpt-5.6-sol` /
embedded `gpt-5.6-luna`) and record the decision. Regenerate
`docs/reference/default-config.md` rows. CAUTION: both config files have
unrelated uncommitted modifications in the working tree — do not revert or
clobber them; edit additively. Update runbook section 6.

Step 5 — Cleanup: de-hardcode model references.
- Convert the two discovery integration tests
  (`test_openai_responses_get_models_includes_gpt_5_6_family_real_api`,
  ChatGPT model-discovery manual test) to derive expected ids from the
  checked-in snapshot instead of a hardcoded family set.
- Centralize the `os.getenv("OPENAI_RESPONSES_CHATGPT_MODEL") or "gpt-5.6-luna"`
  fallback (11 sites) into one shared helper reading the newest snapshot
  model.
- Review `test_checked_in_snapshot_has_gpt_6_family_and_no_priority_tiers`
  exact-price assertions: keep one-time parser-correctness coverage on
  fixtures; convert the permanent checked-in assertions to structural checks
  plus "every snapshot catalog model has a pricing entry".
- Remove remaining prose model lineups that duplicate the snapshots (plugin
  README reasoning-keys list stays as UI documentation but should note the
  authoritative source). Update runbook section 7 with the conversions.

Step 6 — Pricing parser tier normalization.
Add a deliberate rule mapping the two ultrafast page rows to a single
`ultrafast` service-tier key (decide list vs promotional value; record the
choice), covering `gpt-6-astra`/`gpt-6.1-sol` (single row) and the GPT-6.2
models (two rows). Add a parser unit test on fixture HTML. Re-run the pricing
refresh and tests. Update runbook section 2 with the new page-row shape.

Step 7 — Verification and runbook close-out.
Run `pytest plugins/openai_responses/tests -q` (note: collection of
`test_openai_responses_chatgpt_usage_manual_integration.py` currently fails in
the dev venv for a missing `cost_tracking_plugins` install — pre-existing,
report separately), `pytest application/python/tests -q`, the hosted-API
slice, and the ChatGPT saved-login slice with
`CHATGPT_TEST_STATE_DIR="$HOME/.crystal"`. Report skips with exact reasons.
`ruff check` + `black` on touched files. Final runbook pass: every section
reflects what this update actually did. Completion notes in this file.

### Implementation decisions and open questions

- Default-model bump to `gpt-6.2-sol`: RESOLVED by owner (2026-11-21) — set in both default configs.
- Daybreak / codex-auto-review instruction imports: recommend continuing to
  skip and documenting it; confirm during Step 2.
- Ultrafast list-vs-promotional value choice in Step 6: recommendation is to
  record both under distinct explicit keys (`ultrafast_list`,
  `ultrafast_promotion`) rather than dropping one price.

### Documentation

- `plugins/openai_responses/docs/development/model-update.md` (after every step)
- `application/python/agent_terminal_app/default_config/codex/README.md` (Step 2)
- `docs/reference/default-config.md` (Step 4)
- `plugins/openai_responses/README.md` reasoning-keys section (Step 3/5)

### Task checklist

- [x] Step 1: models snapshot refresh + structural snapshot tests
- [x] Step 2: dated instruction imports (3 new + 4 drift) + config rows + codex README
- [x] Step 3: reasoning patterns for the new family
- [x] Step 4: default configs + default-model decision
- [x] Step 5: de-hardcode tests and docs
- [x] Step 6: ultrafast tier parser normalization
- [x] Step 7: verification, lint, runbook close-out, completion notes

### Requirement verification

- Snapshot contains new models: unit test on the checked-in snapshot (Step 1)
  plus the real-API discovery test deriving ids from the snapshot (Step 5).
- Instruction delivery: model-selection unit tests under
  `application/python/tests/` plus one real-API and one ChatGPT saved-login
  instruction-delivery test per the prior release pattern (Step 2/7).
- Reasoning efforts: reasoning extension unit tests asserting the offered set
  for each new model id (Step 3).
- Pricing: parser fixture test for ultrafast rows + structural pricing
  snapshot test (Step 6).
- Configs: default-config effective-agent tests under `application/python/tests`
  (Step 4).

### Additional implementation verification

- Full plugin + application suites; hosted and saved-login slices; lint/format
  on all touched files (Step 7).

## Implementation Notes

- Import commit used: `586bd4b891fab95ad3abf9ff57e38746c63d7499`
  (2026-11-21 `origin/main`); all current templates introduced upstream
  2026-11-17 by `6c0cee502d21` (#62106), so every dated file carries
  `20261117` including gpt-6.1-terra (its 2026-10-26 `126a0ee92ed2`
  introduction was superseded before first import).
- Discovery: imports must also write byte-identical reference copies under
  `default_config/system_messages/reference/default-system-instructions/codex/`
  (asserted by selection tests). Recorded in runbook section 4.
- An f-string quoting bug produced a literal `{DATE}` filename for one
  variables file during import; caught and fixed immediately. Runbook note
  added.
- Upstream now ships `instructions_variables: null`; imports keep recording
  `{}` per the established convention (noted in codex README).
- `gpt-6.2-sol` and `gpt-6.2-astra` share one 25933-char template upstream;
  `gpt-6.1-terra` is byte-identical to `gpt-6-astra`. Both facts are pinned
  in the new selection test and documented in the codex README.
- Bare `gpt-6.2`/`gpt-6.1`/`gpt-6` aliases deliberately keep the
  unknown-model effort set (no bare-alias pattern for numeric 6.x families,
  unlike the 5.6-era entry); pinned by a reasoning-extension test.
- Pricing parser: added snake-case tier-label normalization in
  `normalize_service_tier`; "UltraFast list"/"UltraFast promotion" rows now
  parse as `ultrafast_list`/`ultrafast_promotion`. Snapshot re-refreshed with
  normalized keys.
- The structural pricing test initially flagged hidden catalog models
  (daybreak, codex-auto-review) as missing pricing; the cross-file invariant
  was scoped to public numeric `gpt-*` ids, which is where a missed refresh
  actually shows up.
- `docs/reference/default-config.md` does not exist as a checked-in file;
  the docs site generates it from `config.json` at preparation time. Plan
  text and runbook corrected.
- Working-tree safety: both default config files carried the owner's
  unrelated uncommitted Anthropic-auth edits; all Step 4 edits were additive
  in different sections and left those intact.

## Completion Notes

Completed 2026-11-21. All seven steps executed; every requirement has
evidence.

Outcome:

- Model catalog snapshot refreshed at `586bd4b891` (+`gpt-6.1-terra`,
  +`gpt-6.2-astra`, +`gpt-6.2-sol`, six description updates, no retires).
- Pricing snapshot refreshed twice (initial + post-parser-fix); new models
  priced; ultrafast tiers keyed `ultrafast`/`ultrafast_list`/
  `ultrafast_promotion`.
- Dated `20261117` instruction files imported for 7 models (3 new dirs +
  4 drift refreshes) with reference copies; `codex_developer_messages`
  repointed; codex README updated; reference README gained a maintenance
  pointer.
- Reasoning patterns added for the GPT-6.2 family and gpt-6.1-terra
  (`low`..`ultra`).
- Default model set to `gpt-6.2-sol`: `codex-openai` agent
  (`config.json`) and all three hardcoded model sites in
  `embedded-ios/config.json` (reviewer profile + provider, openai profile,
  reviewer provider).
- De-hardcoding: shared `tests/default_test_model.py` helper (9 fallback
  sites across 6 files), snapshot-derived discovery expectations (real-API
  flagship + ChatGPT newest-family), structural models/pricing snapshot
  tests with cross-file coverage invariant, per-release regression tests
  replace lineup assertions, docs point at snapshots instead of enumerating
  models.

Requirement evidence:

- Snapshot content: `test_november_2026_release_snapshot_contains_gpt_62_family`
  + `test_checked_in_codex_snapshot_is_structurally_valid_and_fresh` (19
  codex-models unit tests pass).
- Instructions: 71 selection tests pass across the five selection suites;
  live ChatGPT round-trip for gpt-6.2-sol 20261117 instructions
  (`test_terminal_default_config_codex_gpt62_sol_system_instructions_chatgpt_manual_integration.py`,
  2 passed) and the 6 existing repointed-model manual tests pass.
- Reasoning: `test_get_ui_elements_gpt_62_and_terra_options`,
  `test_initialize_request_injects_ultra_for_gpt_62_sol`, bare-alias
  fallback test (108 reasoning tests pass).
- Pricing: `test_extract_visible_text_token_tier_pricing_normalizes_multi_word_tier_labels`
  + `test_checked_in_snapshot_is_structurally_valid` (55 pricing/codex
  tests pass).
- Configs: `test_default_config_codex_openai_uses_current_chatgpt_model`
  (updated to gpt-6.2-sol), embedded reviewer assertion updated, gpt-6.2
  reasoning-context param added (19 default-config/embedded tests pass).

Verification performed:

- Plugin suite: 538 passed (excluding
  `test_openai_responses_chatgpt_usage_manual_integration.py`, which fails
  collection in the dev venv because the `cost-tracking` plugin package is
  not installed — pre-existing, verified on a clean stash earlier; reported
  separately below).
- Application suite: 646 passed, 3 skipped, 2 failed — both failures in
  `test_anthropic_auth_terminal_lifecycle.py` belong to the owner's
  unrelated uncommitted Anthropic-auth work, not this task.
- Hosted API slice: NOT RUN — every request failed with
  `429 credit_balance_exhausted` ("You have no credits remaining"); the 64
  failures are quota-gated, not code failures.
- ChatGPT saved-login slice: 11 passed (plugin, incl. snapshot-derived
  discovery on the live backend) + 8 passed (application instruction tests);
  credentials valid through 2026-11-25; no tokens printed.
- `ruff check` and `black` clean on all touched files (7 pre-existing lint
  findings exist in untouched plugin test files).

Not run / deferred:

- Real-API instruction-delivery test for gpt-6.2-sol (blocked by API
  credits; the ChatGPT round-trip covers live instruction delivery, and the
  selection tests cover compilation — add the real-API test at the next
  release or when credits are restored).
- `docs_site` regeneration of the default-config reference page happens at
  site preparation; nothing to run here.

Deviations: none from the approved plan; the ultrafast keying recommendation
(distinct explicit keys) was implemented as planned.
