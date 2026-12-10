# Delivered: cache reporting, ChatGPT system prompt placement, marker rename, footer cache fields

Parent Task: tasks/20261202-openai-prompt-cache/000-main.md

Completed scope of the OpenAI prompt-cache work (2026-11-17 → 2026-12-02):
backend-reported cached tokens in cost reconstruction, ChatGPT-mode system
prompt placement, the `saved_credentials` marker rename, and cache-write
fields in the message footer. All changes are in the working tree,
uncommitted (no commit was requested).

## Requirements checklist

- [x] API-equivalent cost reconstruction reads `cached_tokens` from the
  backend usage (Change B) — `chatgpt_usage_cost.py`,
  `reconstruct_chatgpt_api_equivalent_usage.py`, tests
  `test_openai_responses_chatgpt_usage_cost_unit.py`.
- [x] ChatGPT-mode requests keep the leading system/developer message in
  `input`, sent as `developer` because the ChatGPT endpoint rejects `system`
  input messages; stored history keeps `system` (Change A) —
  `openai_responses_runtime.py`
  (`prepare_input_and_instructions_for_endpoint`), provider
  `call_api`/`stream_api`, native compaction restore
  (`_build_compaction_input` / `_restore_leading_system_or_developer_message`).
- [x] Verified live on gpt-6.2-sol, gpt-6.1-terra, gpt-5.6-luna (cheapest model
  per line via `tests/default_test_model.cheapest_chatgpt_test_model`):
  request shape, follow-up turn, native compaction, post-compaction turn.
- [x] `system_message_as_instructions` / `strip_leading_system_or_developer_message`
  remain available as explicit opt-ins for endpoints that require them.
- [x] Marker rename: tests needing locally saved login files are
  `saved_credentials`; only human-driven login tests are `manual`.
- [x] Message footer: `cached:` from the backend in both auth modes,
  `cache write:` when the backend reports writes, `cache write≈` modeled
  (`usage_cache_write_tokens_modeled`) in ChatGPT mode when input ≥ 1,024 and
  no backend write is reported; gated by `show_estimated_cached_tokens`.

## Execution plan

Status: Approved (executed in earlier sessions of the same conversation).

## Implementation Notes

- Live manual test initially failed with
  `400 {'detail': 'System messages are not allowed'}` → the ChatGPT-mode
  `system→developer` rewrite of the outgoing copy was added.
- A cache-hit assertion in the live test was removed on request: hit rate is
  not deterministic on 6.2 (benchmark instead, see 020).
- The 32-token probe prompt was below the 1,024-token cache minimum; the live
  test pads the system prompt with stable reference text.
- `chatgpt-auth-app` device-login test was not gated and hung in default
  runs → `@pytest.mark.integration` added (`test_manual_device_login_flow`).
- pyright fixes in `chatgpt_usage_cost.py` (typed `details`).

## Completion Notes

Outcome: all requirements above delivered and verified; nothing committed.

Evidence:
- `pytest plugins/openai_responses/tests -q` → 596 passed (2026-12-02).
- `pytest plugins/openai_responses/tests -q -m "integration and not
  saved_credentials and not api"` → 18 passed.
- Live `saved_credentials` test
  `test_openai_responses_chatgpt_visible_system_message_round_trip_and_compaction`
  passed on all three lines (gpt-6.2-sol, gpt-6.1-terra, gpt-5.6-luna).
- Footer unit tests in `test_openai_responses_usage_extension_unit.py`
  (modeled cache write, threshold, UI elements).
- `ruff` clean on changed files; `black` applied.

Files (owned by this scope):
- `plugins/openai_responses/src/openai_responses_plugins/`:
  `openai_responses_runtime.py` (Change A helpers),
  `openai_responses_native_compaction_extension.py`,
  `chatgpt_usage_cost.py`, `openai_responses_usage_extension.py` (footer).
- `plugins/openai_responses/tests/`: `default_test_model.py`,
  `test_openai_responses_provider_unit.py`,
  `test_openai_responses_native_compaction_extension_unit.py`,
  `test_openai_responses_usage_extension_unit.py`,
  `test_openai_responses_chatgpt_usage_cost_unit.py`, renamed
  `*_saved_credentials.py` files, `test_chatgpt_auth_app_manual.py`,
  `test_mcp_oauth_manual.py`, `test_terminal_default_config_codex_*_saved_credentials.py`,
  `test_chatgpt_auth_account_status_saved_credentials.py`.
- Marker config: `plugins/openai_responses/pyproject.toml`,
  `application/python/pyproject.toml`, `plugins/chatgpt-auth-app/pyproject.toml`,
  `plugins/anthropic-auth-app/pyproject.toml`, `plugins/bridge-auth-app/pyproject.toml`,
  `plugins/mcp-shared/pyproject.toml`, `package.json`,
  `mobile/crystal-lattice-control-rn/scripts/run_embedded_provider_bundle_tests.py`,
  `application/python/tests/test_repo_run_script.py`.
- Docs: `plugins/openai_responses/README.md` ("System prompt placement for
  ChatGPT mode", footer fields), `docs/development/cost-estimation.md`,
  native-compaction `technical-spec.md`/`requirements.md`,
  `docs/development/model-update.md`,
  `application/python/docs/development/agent-creation.md`,
  root `AGENTS.md`, `plugins/openai_responses/AGENTS.md`,
  `maintainer/guidance/current/sections/root-testing.md`,
  `maintainer/guidance/targets/crystal-lattice/AGENTS.md.in`,
  `plugins/mcp-shared/tests/README-mcp-oauth-manual.md`.
- User config (outside repo): `~/.crystal/config.json` →
  `agents.codex-openai.enable_request_debug_log: true`.

Not included: the provider-local wire observer/transformer registry and the
cache-boundary policy written on 2026-12-02 — they are superseded by the core
`prepare_request` hook and tracked in 020.
