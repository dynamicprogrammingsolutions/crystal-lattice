# Model discovery

The OpenAI Responses provider separates which models can be listed from which
settings it knows about each model. An exact model ID is used for the join.

## API-key mode

The configured API endpoint's `/v1/models` response supplies the picker. The
provider enriches those IDs from the Codex catalog but does not add IDs that
the API did not list. An API-listed model can be used immediately, even if the
catalog does not know it yet. When discovery fails, the picker still accepts
manually entered model IDs.

## ChatGPT mode

The Codex catalog supplies the picker before or after login. Only entries with
list visibility are shown; manually maintained model IDs can fill gaps but do
not override catalog entries. Catalog presence is not proof of entitlement.
The provider does not call ChatGPT's authenticated `/models` endpoint.

## Shared capability catalog

Discovery refreshes `openai/codex`'s `codex-rs/models-manager/models.json` from
GitHub at most once per five minutes per process. UI and request validation use
that same cache without fetching it again. A network failure, empty response,
or incompatible response falls back to the bundled `openai_codex_models.json`.
Before the first discovery call, the bundled data is available offline.

The catalog stores reasoning options, verbosity support, and their defaults.
Catalog defaults are informational and never written to requests implicitly.
An explicitly disabled capability has no control. If metadata is missing for
one capability, that control falls back independently: `none`, `low`, `medium`,
`high`, `xhigh`, `max` for effort, or `low`, `medium`, `high` for verbosity.
The endpoint can still reject an explicit setting on an uncatalogued model.
See [Reasoning controls](reasoning-controls.md) for Codex-only modes.

## Refresh the bundled snapshot

```bash
python plugins/openai_responses/scripts/refresh_openai_responses_models.py
```

See [Model update](model-update.md) for the full runbook. The bundled artifact
records its schema version, source commit (when available), and fetch time.
