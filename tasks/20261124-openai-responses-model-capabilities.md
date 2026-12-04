# Use the Codex catalog for OpenAI Responses model capabilities

Use one Codex catalog for reasoning effort and verbosity across API-key and
ChatGPT auth. Let users select those settings for new models before catalog
metadata arrives, but send neither setting unless explicitly configured.

## Requirements checklist

- [x] Both auth modes use the same Codex capability catalog and fall back to a
  bundled local copy when the fresh catalog is unavailable or incompatible.
  ChatGPT discovery never calls its own `/backend-api/codex/models` endpoint.
- [x] Reasoning and verbosity controls reflect available model data. Resolve
  each control independently: if its values are unknown and the capability
  is not explicitly disabled, offer `low`, `medium`, `high` for verbosity and
  `none`, `low`, `medium`, `high`, `xhigh`, `max` for reasoning effort.
  Explicitly disabled capabilities do not get fallback controls.
- [x] Unless the user or their config explicitly sets a value, OpenAI Responses
  requests omit `text.verbosity` and `reasoning.effort`, including when the
  catalog declares a default. The UI can show that catalog default without
  selecting, saving, or sending it. Clearing an override restores the agent's
  explicit setting if there is one; otherwise the field is omitted.
- [x] Remove the Codex-specific `ultra` effort from the OpenAI Responses
  controls. Do not send or reinterpret an existing saved `ultra` value.

## Supporting facts

- The public API's `/v1/models` returned IDs and list metadata, but no
  reasoning or verbosity capabilities. ChatGPT's own `/models` returned an
  empty list for the plugin's current client version and different, incomplete
  lineups for other tested versions. Neither endpoint replaces the catalog.
- The bundled snapshot currently keeps ID, name, and description. The
  provider's final model normalization reduces entries to ID and optional
  name. Verbosity is gated by a `gpt-5` name check; reasoning effort uses a
  separate regex table. Neither consumes the catalog's capability fields.
- In Codex revision `586bd4b891`, `codex-rs/models-manager/models.json` lists
  the relevant metadata. Codex itself sends catalog defaults when there is no
  override; the requested plugin behavior deliberately differs. In that
  revision `ultra` is a local mode: both GPT-6.2 models resolve it to `xhigh`
  through `multi_agent_reasoning_effort`, and Codex uses it to select proactive
  delegation in multi-agent v2. The plugin currently sends literal `ultra`.

## Execution plan

Status: Approved

Separate **model availability**, **supported settings**, and **explicit
request settings**. Keep `/v1/models` as the API-key picker’s availability
source, so an API-listed model does not have to wait for a catalog update.
Enrich those IDs from the shared Codex catalog rather than adding catalog-only
IDs to the API picker. The ChatGPT picker uses the effective Codex catalog
and honors visibility. Catalog presence is not proof of entitlement. Keep the
existing manual model source as a gap-filler, not an override for catalog data.

Use one provider-local loader and capability resolver, shared by discovery,
UI, and request validation. Refresh the bundled `openai_codex_models.json`
through the existing script and record schema version and upstream provenance.
Keep the fields needed for selection and settings: ID, display metadata,
visibility, `support_verbosity`, `default_verbosity`,
`supported_reasoning_levels`, `default_reasoning_level`, and the metadata
needed to identify Codex-specific modes. Validate fresh data before using it;
reject incompatible shapes rather than turning them into an apparently empty
catalog. Use the bundled snapshot on fetch or validation failure. Cache the
effective catalog for reuse; do not fetch it separately in UI and request
hooks. Missing optional metadata is distinct from explicit `false` or a
documented explicit no-effort declaration. Look up the selected model by exact
ID, including manually entered IDs, and replace name-based effort and
verbosity gates with resolved capabilities.

Use the existing settings controls. Display a recognized catalog default as
informational text (for example, **Codex catalog default: low; not sent**),
not as an effective config value. Leave unset values visibly unset or labeled
**Provider default**. Apply only explicit valid agent or session settings.
Audit the desktop/server OpenAI provider's inherited `medium` and embedded iOS
OpenAI/reviewer `low` so bundled defaults don't silently send effort. Leave
user-authored settings and unrelated providers unchanged. Keep
`show_verbosity_ui: false` as a presentation-only option, and preserve
unrelated `text` and `reasoning` options when shaping requests. Do not infer
Pro mode or reasoning retention from the fallback effort list.

### Implementation decisions and open questions

- **`ultra` removed (owner decision).** Existing saved values are ignored
  rather than mapped to another effort or rewritten on disk. This does not
  change the separate `ultrafast` service tier.

### Documentation

- Update the plugin README for users: available settings, what “Provider
  default” means, and how to override or clear values.
- Update the plugin's model-discovery guide and model-update runbook for
  maintainers: shared catalog, fallback validation, no ChatGPT model-list
  requests, and which metadata to preserve. Remove instructions to add regex
  gates for new models.
- Update embedded/default configuration guidance if examples describe the
  previous bundled defaults.

### Task checklist

- [x] Extend snapshot generation and add shared loading, validation, and
  capability resolution.
- [x] Wire both discovery paths to shared capabilities and remove ChatGPT
  `/models` discovery and obsolete request plumbing.
- [x] Wire settings and request shaping to the resolver; remove implicit
  OpenAI Responses defaults from bundled configs; implement the approved
  `ultra` behavior.
- [x] Add regression coverage, run verification, and update the maintained
  documentation.

### Requirement verification

- **Catalog and discovery:** Use valid, unreachable, and incompatible live
  catalog fixtures to exercise both API-key and ChatGPT discovery through the
  provider. Verify both use the same capability data and bundled fallback,
  API-only IDs remain selectable, and no ChatGPT `/models` request occurs
  even on failure.
- **Choices and defaults:** Verify exact catalog choices for known models,
  both requested fallback sets for an API-listed and a manually entered
  unknown ID, partial metadata, and no fallback for explicitly disabled
  capabilities. Verify defaults are informational and that model changes
  refresh the choices.
- **Request behavior:** Record outgoing payloads through the real plugin
  pipeline for both auth modes. Assert field omission with the shipped
  desktop/server and embedded defaults, correct serialization for explicit
  settings, and omission again after clearing the last explicit setting.
  Include an app integration check through the production frontend backend
  adapter and public HTTP settings API for selection and reset.

### Additional implementation verification

- Run focused tests, then the OpenAI Responses and application suites. Run
  shared frontend tests if its settings rendering changes. Smoke-test the
  official API and ChatGPT saved-login request paths when available; record
  why a hosted run was not performed rather than counting it as passed.

## Implementation Notes

- The bundled version-2 snapshot was generated from the verified local Codex
  commit `586bd4b891fab95ad3abf9ff57e38746c63d7499`. Discovery attempts a
  bounded fetch and caches the result per process; UI and request hooks only
  read cached catalog data or the bundled snapshot.
- Remove `ultra` from choices and request shaping, including an old raw
  `request_options.reasoning.effort: "ultra"`; leave saved config unchanged.
  The catalog retains the original source fields and `ultrafast` service tier
  behavior is unchanged.

## Completion Notes

- The shared catalog, bundled fallback, and exact-ID capability resolution
  are implemented for both auth modes. Catalog defaults are informational;
  the bundled desktop/server and embedded OpenAI Responses configs no longer
  supply an implicit effort. The user can still configure either control.
- Verification: 534 passed in the default plugin suite; 650 passed and 3
  skipped in the default application suite with the Anthropic auth plugin
  source on `PYTHONPATH`. The new `backend.openai-model-controls` integration
  passed through the production frontend adapter and FastAPI against
  loopback Responses endpoints for both auth modes. It covers defaults,
  overrides, reset, model switching, and captured request fields.
- The additional non-hosted plugin integration slice had 12 passes and one
  baseline failure, reproduced at `458383b9`: the Flex/Fast settings test
  still expects no `fast_mode_tier` selector. It was left outside this task.
  No hosted API or saved-login inference was run; local endpoint results do
  not verify hosted acceptance.