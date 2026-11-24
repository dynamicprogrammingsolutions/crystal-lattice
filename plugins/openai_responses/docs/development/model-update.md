# Model update

This page is the recurring runbook for updating this package after OpenAI
publishes new models, changes prices, or changes the Codex CLI instruction
templates. Every step says what to run or change, what to verify, and what to
document. When a step is executed, keep this page current; new findings
(parser quirks, new page layouts, new metadata fields) are recorded here so
the next update is faster.

The overall flow, in order:

1. [Refresh the model catalog snapshot](#1-refresh-the-model-catalog-snapshot)
2. [Refresh the pricing snapshot](#2-refresh-the-pricing-snapshot)
3. [Check upstream instruction template drift](#3-check-upstream-instruction-template-drift)
4. [Import dated instruction templates](#4-import-dated-instruction-templates)
5. [Update reasoning-effort patterns for new families](#5-update-reasoning-effort-patterns-for-new-families)
6. [Update default configs](#6-update-default-configs)
7. [Clean up hardcoded model references](#7-clean-up-hardcoded-model-references)
8. [Run verification](#8-run-verification)

Steps 1–3 are cheap enough to run any time upstream may have moved. Steps 4–7
belong to a full model update and are normally planned in a task file (see
`tasks/` for prior examples such as `20260927-gpt-6-sol-luna-model-update.md`).

## Upstream sources

- Codex model catalog (authoritative for model ids, display names,
  descriptions, and instruction templates):
  `openai/codex` `main` `codex-rs/models-manager/models.json`
  (historical location pre-`models-manager`: `codex-rs/core/models.json`).
- OpenAI pricing pages (authoritative for per-model and per-tier prices):
  `https://developers.openai.com/api/docs/pricing` (the refresh script records
  the exact page URLs in the snapshot entries' `source_url`).

## Service tier reference

Re-verify these facts at every model update; they affect the Fast mode
extension's wire values and the pricing tier keys (verified against
`openai/codex` `586bd4b891` on 2026-11-21):

- Codex sends `service_tier: "priority"` as the wire value for the fast
  tier on **both** auth modes (`ServiceTier::Fast.request_value()` in
  `codex-rs/protocol/src/config_types.rs`). `"fast"` is the config/display
  spelling only. Our plugin intentionally differs for API auth: it sends
  `fast` (owner-verified as accepted by the official API).
- The ChatGPT backend (`chatgpt.com/backend-api/codex`) rejects `fast`
  with `400 Unsupported service_tier`; only `priority` works there.
- `ultrafast` uses the wire value `ultrafast` on both backends. Upstream's
  catalog advertised it for `gpt-5.6-sol` until 2026-09-21
  (`cf6754e682` removed it) while the pricing pages kept publishing
  `ultrafast` / `ultrafast list` / `ultrafast promotion` rows — tier
  availability and pricing can shift independently. Saved-login runs on
  `gpt-6.2-sol` (2026-11-21) had `priority` and `ultrafast` requests
  accepted but reported as `default`, so reported tiers are unreliable;
  verify with the benchmark speedup check
  (`benchmark/README.md` → "Tier speedup check").
- Catalog fields we do not consume: `additional_speed_tiers` (alternative
  fast-support signal; values like `fast`) and `default_service_tier`
  (catalog default; codex never auto-applies it — `"default"` is the
  no-tier sentinel).

## 1. Refresh the model catalog snapshot

```bash
python plugins/openai_responses/scripts/refresh_openai_responses_models.py
```

- Writes `src/openai_responses_plugins/data/openai_codex_models.json` from the
  latest `openai/codex` `main` commit and records `source_commit` and
  `fetched_at` in the snapshot itself.
- The snapshot replaces its previous content: retired upstream models drop out
  and new models appear. Review the diff and note the added/removed ids.
- Read the current model list from the snapshot itself, never from prose docs
  (prose lists go stale immediately).

Verify: `pytest plugins/openai_responses/tests/test_openai_responses_codex_models_unit.py -q`.

Snapshot-state coverage convention (applied since the 2026-11 update):

- The permanent checked-in snapshot test asserts structural invariants only
  (sorted keys, key/id match, non-empty name/description, 40-char
  `source_commit`, `fetched_at` parses and is within 200 days). It never
  names models, so ordinary releases do not touch it.
- Each release adds its own small regression test (for example
  `test_november_2026_release_snapshot_contains_gpt_62_family`) asserting the
  newly published ids. The next release replaces it instead of growing a
  permanent lineup list.

Document: the snapshot's `source_commit` is self-recording; mention new or
retired model ids only in the change description and in
`application/python/agent_terminal_app/default_config/codex/README.md` when
instruction assets change.

## 2. Refresh the pricing snapshot

```bash
python plugins/openai_responses/scripts/refresh_openai_responses_pricing.py
```

- Writes `src/openai_responses_plugins/data/openai_model_pricing.json` from
  the official OpenAI pricing pages and records `fetched_at`.
- The refresh merges page entries into the snapshot; existing entries are
  updated in place and new models are added. Review the diff for changed
  prices, not just new models.
- The parser supports three-price and four-price rows (with cache-write
  pricing). Tier labels are normalized to snake-case service-tier keys, so
  multi-word page rows like the ultrafast tier's "UltraFast list" /
  "UltraFast promotion" become `ultrafast_list` / `ultrafast_promotion`
  (single-row models key it plainly as `ultrafast`). When OpenAI introduces a
  new row or tier shape, verify the parsed keys are real service tiers; the
  structural snapshot test fails on any tier key that is not a snake-case
  token.

Verify: `pytest plugins/openai_responses/tests/test_openai_responses_pricing_unit.py -q`.

Document: record genuinely changed prices in the change description. The
snapshot's `fetched_at` and per-entry `source_url` are self-recording.

## 3. Check upstream instruction template drift

The instruction templates shipped in
`application/python/agent_terminal_app/default_config/codex/` are imported
from the same upstream catalog. Upstream edits them independently of model
additions, so check drift even when no new model was published:

1. `git -C ../codex fetch origin main` (or the equivalent for your checkout).
2. Compare each upstream `model_messages.instructions_template` hash against
   the newest dated `model_messages.instructions_template.*.md` file per model
   directory, and list upstream slugs with no local directory.
3. For each changed or new template, walk the upstream history of
   `codex-rs/models-manager/models.json` (oldest commit first) to find the
   commit and date the current template content was introduced. That date
   becomes the dated filename suffix. The full import protocol is documented
   in `application/python/docs/development/agent-creation.md`.

Drift findings to record: which models changed, the introducing upstream
commit and date, and a one-line characterization of the content change.

## 4. Import dated instruction templates

Per the protocol in
`application/python/docs/development/agent-creation.md`: add new dated files
(`model_messages.instructions_template.YYYYMMDD.md`,
`instructions_default.YYYYMMDD.md`, persistent-instructions provenance copy,
empty `instructions_variables` where applicable), repoint the
`codex_developer_messages` config rows, keep all previous version files, and
update `default_config/codex/README.md` with import commits, dates, hashes,
and family notes.

Import details learned in the 2026-11 update:

- Every dated asset must ALSO be copied byte-identically to the reference
  archive at
  `default_config/system_messages/reference/default-system-instructions/codex/<model>/`;
  the selection tests assert asset/reference equality per file.
- Since upstream removed personality variables, `instructions_default` is
  byte-identical to the raw template; upstream now ships
  `instructions_variables: null`, and imports record the empty object.
- Write the dated files with an f-string; a literal `{DATE}` in a filename
  is an easy mistake that the selection tests catch only for variables files.
- A new family may share one template across its members (GPT-6.2 Sol and
  Astra do) and may omit `persistent_instructions` entirely; import what
  upstream publishes, and record shared-content facts (for example
  gpt-6.1-terra being byte-identical to gpt-6-astra) in the codex README and
  the selection tests.
- Selection-test updates per release: bump the family's date/sha256
  constants; add a selection test file for genuinely new models; keep
  previous-version-file assertions intact (they pin the retained history).

## 5. Update reasoning-effort patterns for new families

`openai_responses_reasoning_extension.py` gates the offered effort set,
Pro mode, and reasoning context per model family with regex patterns. Upstream
publishes the authoritative facts in `supported_reasoning_levels` /
`default_reasoning_level` per model; read them from the catalog and encode
them as a pattern entry so a new family gets its real effort set.

Findings from the 2026-11 update:

- Pro mode and reasoning-context gating key on the effort tuple, so a new
  family with the `low`..`ultra` set gets both controls for free once its
  pattern is added.
- Bare family aliases: the GPT-5.6-era `^gpt-5\.6(?:-|$)` entry deliberately
  maps the bare alias to Sol options, but the numeric GPT-6.x families have
  no bare-alias pattern — a typed bare alias gets the unknown-model set.
  Keep this per-family decision explicit in tests.
- Update the README reasoning-keys list with the new family and note that
  upstream `supported_reasoning_levels` is authoritative for future families.

## 6. Update default configs

- `application/python/agent_terminal_app/default_config/config.json`:
  `codex_developer_messages` rows for new models; the default `model` for the
  openai providers moves to the current family only as a deliberate product
  decision (record which model and why in the change description).
- `application/python/agent_terminal_app/default_config/embedded-ios/config.json`:
  same treatment for the embedded default.
- The `docs_site` default-config reference page is generated from
  `config.json` by `docs_site/scripts/prepare_mkdocs_site.py` at site
  preparation time; there is no checked-in copy to edit.

## 7. Clean up hardcoded model references

Prefer structural invariants over model-name assertions so ordinary releases
do not force test and doc edits:

- Tests should derive expected model sets from the checked-in snapshots (for
  example, assert the discovery list covers the snapshot ids) instead of
  hardcoding family lists.
- Docs should point at the snapshot for current model lists instead of
  enumerating ids in prose.
- Default test model ids should come from one shared helper or environment
  variable rather than being repeated per file.

When a hardcoded reference is the deliberate regression test for the current
release's change, keep it in that release's own new test, not in the permanent
snapshot-state tests.

Conversions applied in the 2026-11 update (reuse these patterns):

- ChatGPT saved-login tests use `tests/default_test_model.py`
  (`default_chatgpt_test_model()`), which prefers
  `OPENAI_RESPONSES_CHATGPT_MODEL` and otherwise returns the snapshot's
  highest-versioned `gpt-X.Y-sol` flagship — no per-file fallback ids.
- The real-API discovery test asserts the snapshot flagship is present; the
  ChatGPT discovery test asserts the whole newest snapshot family is present.
- The permanent pricing snapshot test asserts structure (full price shapes,
  positive input/output prices, nullable legacy cache prices, snake-case tier
  keys, no `priority`), plus the cross-file invariant that every public
  numeric `gpt-*` catalog model has a pricing entry (hidden/internal models
  like daybreak and `codex-auto-review` are excluded because the pricing page
  never lists them).

## 8. Run verification

```bash
pytest plugins/openai_responses/tests -q
pytest application/python/tests -q
```

Hosted and saved-login slices (report skips with credentials missing or
expired as not run, with the exact reason):

```bash
pytest plugins/openai_responses/tests -m 'integration and api and not slow_integration and openai' -q
CHATGPT_TEST_STATE_DIR="$HOME/.crystal" \
  pytest plugins/openai_responses/tests -m 'manual_integration and integration and openai' -q
```

Never print access tokens, refresh tokens, id tokens, account ids, or emails.

Reporting conventions learned in the 2026-11 update:

- A hosted-API run can fail wholesale with `429 credit_balance_exhausted`
  (no credits on the key). That is a quota gate, not a code failure: report
  the slice as not run with that exact reason instead of counting red tests.
- `test_openai_responses_chatgpt_usage_manual_integration.py` fails
  collection in a dev venv unless the `cost-tracking` plugin package is
  installed (`pip install -e plugins/cost-tracking`); exclude it or install
  the plugin, and say which happened.
- The saved ChatGPT login expires roughly every five days; check
  `expires_at` in `auth/chatgpt-auth.json` before the run and re-login via
  the chatgpt-auth action when needed.
