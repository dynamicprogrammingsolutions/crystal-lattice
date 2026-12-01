# OpenAI Responses Plugin Guidelines

This is the `openai_responses` provider plugin package (provider + provider
extensions + features) for the AI Agent Platform, plus maintainer scripts and
benchmark tools that are not part of the runtime plugin.

## Layout

- `src/openai_responses_plugins/`: the plugin package.
  - `openai_responses_provider.py`: transport, SDK calls, Responses-native
    conversion, model discovery.
  - `openai_responses_codex_models.py`: Codex catalog fetch/validation and capability resolution,
    checked-in model snapshot loading.
  - `openai_responses_pricing.py`: pricing snapshot loading and merge.
  - `openai_responses_reasoning_extension.py`: reasoning effort / Pro mode /
    reasoning context gating.
  - `data/`: checked-in snapshots (`openai_codex_models.json`,
    `openai_model_pricing.json`, `openai_chatgpt_manual_models.json`).
- `scripts/`: maintainer scripts (snapshot refresh, usage journal inspection,
  API-equivalent usage cost reconstruction and per-percent reporting, session
  usage sanitization). Not runtime plugin code.
- `benchmark/`: tier/latency benchmark runners. Not runtime plugin code.
- `docs/development/`: implementation and maintenance docs.
- `tests/`: package tests; default run excludes `integration` and
  `manual_integration` markers.

## Model update (recurring)

When OpenAI publishes new models, changes prices, or the upstream Codex CLI
changes instruction templates, follow the runbook in
`docs/development/model-update.md`. Summary:

1. `python plugins/openai_responses/scripts/refresh_openai_responses_models.py`
   — refresh the checked-in model catalog snapshot.
2. `python plugins/openai_responses/scripts/refresh_openai_responses_pricing.py`
   — refresh the checked-in pricing snapshot.
3. Check upstream `openai/codex` instruction template drift and import dated
   template files per
   `application/python/docs/development/agent-creation.md`.
4. Verify model capability metadata, update default configs,
   and clean up hardcoded model references per the runbook.

Every executed step updates the runbook page with anything the next update
needs to know (new parser quirks, new page layouts, new metadata fields).

## Conventions

- Read current model facts from the checked-in snapshots or the live upstream
  catalog, never from prose documentation.
- Prefer structural test invariants (sorted keys, required fields, coverage of
  snapshot ids) over hardcoded model-name assertions; model lineups change
  every release.
- ChatGPT saved-login tests use `CHATGPT_TEST_STATE_DIR` (default state dir
  convention `auth/chatgpt-auth.json`); report credential-gated skips as not
  run with the exact reason, and never print tokens or account identifiers.
- Package tests run from the repo root after installing core, the app package
  when needed, and this package with `[dev]` extras (see `plugins/AGENTS.md`).
