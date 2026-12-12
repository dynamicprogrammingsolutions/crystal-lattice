# Codex Default System Instructions

This directory contains the model instruction strings bundled with the **Codex CLI** project.

It was moved from `docs/codex-default-instructions/` into the application-local
reference archive at
`application/python/agent_terminal_app/default_config/system_messages/reference/default-system-instructions/codex/`.

Sources:
- Repository: `https://github.com/openai/codex`
- File (current): `codex-rs/models-manager/models.json`
- File (historical, pre-`models-manager`): `codex-rs/core/models.json`
- Commit for the `gpt-6.3-astra` import:
  `640a5d9e2442628656617620ff45059c2c2aacc2` (2026-12-12; the model and its
  template were introduced 2026-12-11 by `219674a394f68f29af6b2a10225c5bd176c9b74c`,
  #67276)
- Commit for the GPT-6.2 family / `gpt-6.1-terra` import and the November
  drift refresh: `586bd4b891fab95ad3abf9ff57e38746c63d7499` (2026-11-21)
- Commit for the `gpt-6.1-sol` import:
  `ca466061d64f0b44f416135c7fd06aa7af850bbc` (2026-10-02)
- Commit for the `gpt-6-sol` / `gpt-6-luna` import, the `gpt-6-astra` and
  GPT-5.6 2026-09-23 template refresh, and the earlier `gpt-5.5` /
  `gpt-5.4` refresh: `ea647275560ffbcd4cf240d048eab44aa66ba9ae`
  (2026-09-27)
- Commit for the original `gpt-6-astra` import: `e9633d7a0226eac91c7a791dc4f92cf8f25df2ae`
  (2026-09-14)
- Commit for the original `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`
  import: `2f7d89b1419bf7064346855b0acde23514b1ebc5` (2026-07-13)
- Commit for older models (`gpt-5` through `gpt-5.4`):
  `39869f74435cb199d56ca5d53cf198f7c5332eec`
- Commit for `gpt-5.5`: `c10f95ddac7b35095d334dece2ebcf69bcde61fc` (2026-04-24)

## Date-versioned files

From 2026-09-14 onward, newly imported instruction versions are stored in
files whose names carry the date that version was introduced upstream, for
example `instructions_default.20260904.md`. The introduction date is found by
walking the upstream `models.json` git history and comparing template
hashes; see `application/python/docs/development/agent-creation.md` for the
protocol. When a newer upstream version is imported, new dated files are
added and the `codex_developer_messages` row is repointed; previous version
files remain in place. Files that predate this protocol keep their original
names.

## What each file means

Each model gets its own subfolder (for example `gpt-5.2-codex/`).

- `base_instructions.md`
  - The raw `ModelInfo.base_instructions` string.
  - Used directly when `model_messages` is missing, or when the client disables personality / overrides base instructions.
  - Upstream removed `base_instructions` from the bundled catalog on
    2026-09-07 (`8e694e955ae02ca737230a5468c55d5847074072`), so imports from
    that point on have no such file.

- `model_messages.instructions_template.md` (only for some models)
  - The raw `ModelInfo.model_messages.instructions_template` string.
  - When present, Codex uses this template in preference to `base_instructions`.

- `model_messages.instructions_variables.json` (only for some models)
  - The raw `ModelInfo.model_messages.instructions_variables` object.
  - Contains the personality strings used to fill the template placeholder.
  - Upstream removed the personality variables on 2026-09-11; newer imports
    record the remaining (empty) object.

- `instructions_default.md`
  - The effective instructions the Codex code produces for `personality = None`.
  - If the model has a template, this equals `instructions_template` with the placeholder filled using `personality_default`.
  - If the model has no template, this equals `base_instructions`.

- `instructions_friendly.md`, `instructions_pragmatic.md` (only for templated models)
  - The effective instructions for those personality settings.

- `model_messages.persistent_instructions.YYYYMMDD.md` (newer imports)
  - The raw `ModelInfo.model_messages.persistent_instructions` string, a
    Codex CLI persistent-mode instruction block.
  - Kept for provenance only; not wired into the default config.
  - Upstream, persistent mode is switched on by selecting the `persistent`
    reasoning effort (`FeatureFlags::persistent_execution_enabled` is
    `reasoning_effort == Persistent`). Only then does Codex inject this block
    as a separate `developer`-role message wrapped in `<persistent_mode>`
    markers (with a replacement notice when the block changes and a removal
    notice when the mode is turned off). It is never part of the base
    developer message. Upstream additionally sends ordinary requests with
    reasoning effort `disabled` in that mode (`resolve_reasoning_effort`).
    This repo never sends the `persistent` effort, so the block is not
    delivered.

## Placeholder behavior

The placeholders used by the bundled templates are:

- `{{ personality }}`
  - Replaced at runtime with a personality string from `model_messages.instructions_variables`.
  - Default selection uses `personality_default` when no explicit personality is set.
  - Upstream removed this placeholder from all bundled templates by 2026-09-11.

- `{{connector_id}}` (GPT-6-Astra and later)
  - Literal text in the app-tagging syntax
    `[$app-name](app://{{connector_id}})`.
  - Upstream renders it literally (it is not a runtime substitution), so it
    is kept verbatim in the imported files.

- `{{plugin_id}}` (GPT-6.3-Astra and the 2026-11-17 GPT-6/6.1 templates)
  - Literal text in the plugin-tagging syntax
    `[@plugin-name](plugin://{{plugin_id}})`, next to the app-tagging syntax
    (introduced upstream 2026-11-17 with the merged `# Plugins and Apps`
    section, and carried by the GPT-6.3-Astra template).
  - Treated the same way as `{{connector_id}}`: kept verbatim.

## GPT-6.3 Astra

Imported from upstream commit `640a5d9e2442628656617620ff45059c2c2aacc2`
(2026-12-12); the model and its template were introduced upstream 2026-12-11
by `219674a394f68f29af6b2a10225c5bd176c9b74c` (#67276 "Add GPT-6.3 Astra to
the Codex model catalogs"), so the dated files carry `20261211`:

- `gpt-6.3-astra`: upstream's `priority: 1` flagship since 2026-12-11 ("Our
  most capable and intuitive model."). It has its own 18141-char template
  (sha256
  `6e6fec53f844610a8e2283eb363f6796ac96ae04a6ac9cdbaab04edc1b968655`) —
  neither the GPT-6.2 template nor the `gpt-6-astra` template. It reasons
  `low` through `ultra` plus the new `persistent` mode (default `low`), has
  empty `instructions_variables`, contains both the `{{connector_id}}` and
  the `{{plugin_id}}` literals, and ships its own 5472-char persistent-mode
  block (sha256
  `f13237bcc5af66c6bd936b34c06238ff5e984139a71b9fc16f19a104a93af829`), which
  differs from the 5737-char block shared by the GPT-6/6.1 models.
- The same upstream commit reworded the `gpt-6.2-astra` description to
  "Previous generation model for complex coding and professional work." and
  moved it to `priority: 3`; no existing instruction template changed (all
  seven GPT-6/6.1/6.2 templates and persistent blocks hash-match their
  `20261117` files).
- The bare `gpt-6.3` alias is intentionally not mapped, like the other
  numeric 6.x families.

## GPT-6.2 family, gpt-6.1-terra, and the November 2026 drift refresh

Imported from upstream commit `586bd4b891fab95ad3abf9ff57e38746c63d7499`
(2026-11-21); all current template content was introduced upstream on
2026-11-17 by `6c0cee502d21` (#62106 "Add GPT-6.2 Sol and Astra to model
catalogs"), so the new dated files carry `20261117`:

- `gpt-6.2-sol` and `gpt-6.2-astra`: introduced upstream 2026-11-17 sharing
  one byte-identical 25933-char template (sha256
  `aa47d2dee261594c4944241b646088730d74d87afa4da8d2da0554540a5e7623`).
  Upstream publishes no `persistent_instructions` for them, so those
  provenance files are absent. `gpt-6.2-sol` was upstream's `priority: 1`
  flagship until 2026-12-11 ("Fast, go-to model for coding and everyday
  work.");
  `gpt-6.2-astra` was "Our most capable model for complex coding and
  professional work." until 2026-12-11, when upstream reworded it to
  "Previous generation model for complex coding and professional work." (see
  GPT-6.3 Astra above). Both reason `low` through `ultra` (default `low`).
- `gpt-6.1-terra`: model introduced upstream 2026-10-26 (`126a0ee92ed2`,
  #57293); its template was replaced on 2026-11-17 with content
  byte-identical to `gpt-6-astra`'s current template (21175 chars, sha256
  `4ddce5803b638f01342f657002289d1307634c677df840eeefdd4bc5b451276d`) —
  only the `20261117` version is imported. "Efficient model that excels at
  visual understanding and computer use."; reasons `low` through `ultra`
  (default `low`); keeps the shared persistent-mode block.

The same upstream commit restructured the shared template for the four
existing GPT-6/6.1 models: the `# Apps (Connectors)` and `# Plugins`
sections were merged into a combined `# Plugins and Apps` section with
reworded skill-location guidance (~28 changed lines per template). The
drifted templates were refreshed as `20261117` dated files for
`gpt-6-astra` (21175 chars), `gpt-6-sol` (18748 chars, sha256
`a8567d97e0fb03f19942650430e0905fd2e092f102e8d98c03fc1b89995619c2`),
`gpt-6-luna` (17793 chars, sha256
`e52174f354e3970ad8de5935fff8d04ddf2890a35659283d163befb56490198c`),
and `gpt-6.1-sol` (21524 chars, sha256
`d12e6dbdfd4a4ddb26a1f6048b69a32b8b32f74e4add9791d1dff7f4cac0b032`);
their `codex_developer_messages` rows were repointed and all previous
version files are retained. The shared 5737-char persistent-mode block is
unchanged. Upstream's `instructions_variables` is now `null` (not an empty
object); imports keep recording the empty object.

The bare `gpt-6.3`, `gpt-6.2`, `gpt-6.1`, and `gpt-6` aliases are intentionally not
mapped; the authoritative Codex catalog publishes only explicit family IDs.
The hidden `gpt-daybreak-*-latest` models and the metadata-only
`codex-auto-review` model continue to have no imported instruction assets.

## GPT-6.1 and GPT-6 family notes

The GPT-6.1 family now comprises `gpt-6.1-sol` and `gpt-6.1-terra` (see
above). `gpt-6.1-sol` was upstream's default catalog model from 2026-09-29;
its `20260929` files (21769 chars, sha256
`e1bdd4f8f0df4b20f4a0ffc8a861ce819df45325d8cecdfb92e80379cf8d142e`)
are retained and the row now points at the `20261117` refresh.

The GPT-6 family comprises `gpt-6-sol`, `gpt-6-luna`, and `gpt-6-astra`. Both families follow the same import shape: templates open with
`You are Codex, an agent based on GPT-6`, contain the literal
`{{connector_id}}` text (see Placeholder behavior), have no personality
placeholder, empty `instructions_variables`, and a shared 5737-char
persistent-mode block (provenance copies only). Their
`codex_developer_messages` rows omit the `personality` field, so every
personality resolves to the same dated file. The bare `gpt-6` and `gpt-6.1`
aliases are intentionally not mapped; the authoritative Codex catalog
publishes only explicit family IDs.

### gpt-6-sol and gpt-6-luna

Imported from upstream commit `ea647275560ffbcd4cf240d048eab44aa66ba9ae`
(2026-09-27); template content introduced 2026-09-22
(`49e95cc73f4e`, #47332), so the dated files carry `20260922`:

- `gpt-6-sol`: 18992 chars, sha256
  `b1dd8718c037906c53a305c5cbccb4a4be35ccbb7837461ec349bfc495412f0d`
  ("Workhorse model for coding and everyday work.").
- `gpt-6-luna`: 18037 chars, sha256
  `b707476816bfe5e571a1bd2179f130fff2b132da5ab8e61063acdb7fd24daf12`
  ("Fast and affordable model for easier tasks.").

### gpt-6-astra

Originally imported from upstream commit
`e9633d7a0226eac91c7a791dc4f92cf8f25df2ae` (2026-09-14) as dated
`20260904` files (template introduced 2026-09-04 by
`83b62a02fab5c0fc797cbc9896c332148f1fd9d0`, #42836). On 2026-09-27 the
drifted template was refreshed as dated `20260923` files (template
introduced 2026-09-23 by `24462234b2ae`, #47397; 21420 chars, sha256
`35bd51b5f577cb7b24cd5f4629e49e37cb724ab57754ce6f8f202001635bab8a`).
The refresh changed exactly one line: the tool-messaging authorization
sentence now allows explicitly-invoked skills/plugins and asks the model
to name and link them. The `20260904` files are retained.

- `instructions_default.20260904.md` — effective developer message
  (sha256 `152dfaeeb552876190962be1c12c93d426840ff12691f648261554a7675a6698`,
  21261 chars). Byte-identical to the raw template: there is no
  personality placeholder and `instructions_variables` is empty.
- `model_messages.instructions_template.20260904.md` — raw upstream template.
- `model_messages.instructions_variables.20260904.json` — empty object.
- `model_messages.persistent_instructions.20260904.md` — Codex CLI
  persistent-mode block
  (sha256 `30747e79e50efb64f91cfff3d5ef1882e347081e81448918d5f7d5358e98c523`,
  5737 chars), kept for provenance only.

## GPT-5.6 family notes

The `gpt-5.6-sol`, `gpt-5.6-terra`, and `gpt-5.6-luna` subfolders were
originally imported from upstream commit
`2f7d89b1419bf7064346855b0acde23514b1ebc5` (2026-07-13; unversioned files).
On 2026-09-14 the drifted upstream templates were imported as dated files
(`instructions_default.20260718.md` and the raw template/variables files)
from commit `e9633d7a0226eac91c7a791dc4f92cf8f25df2ae`; that template
version was introduced upstream on 2026-07-18
(`d26a9bf671b1c03aabfc32e1092d137c1feb3962`, #33961).

Key differences from older templated models:

- The GPT-5.6 templates have **no `{{ personality }}` placeholder**. The personality
  text is embedded directly in the template body.
- The `model_messages.instructions_variables` personality values are empty
  strings, so `instructions_default` is byte-identical to the raw template
  for each GPT-5.6 model.
- Only `instructions_default` files are provided per GPT-5.6 model. No
  `instructions_friendly.md` or `instructions_pragmatic.md` files are created,
  because the upstream provides no distinct friendly/pragmatic prose for these
  models. The default-config `codex_developer_messages` rows for GPT-5.6 omit the
  `personality` field, so all three personality selections (default, friendly,
  pragmatic) resolve to the same file via the fallback path
  in `select_codex_developer_message.py`.

Since the 2026-07-18 upstream refresh, all three GPT-5.6 models share one
byte-identical template; `gpt-5.6-sol` no longer has a distinct variant. The
three directories are kept separate so a future upstream divergence is not
hidden. On 2026-09-27 the drifted template was refreshed as dated
`20260923` files (introduced 2026-09-23 by `24462234b2ae`, #47397; 17730
chars, sha256
`a91357a1cd2727a0be06d461248d6e3a7274746e38108f548a3adf2cc2430415`) —
a one-line heading change (`# Destructive Actions` →
`# Destructive actions`). The `20260718` files (sha256
`cbefa6b0bede0e332d957fca70ccacf9f12f4c0ecdf81b819e5cbe1a3b16e265`) are
retained. The 2026-07-13 import's distinct Sol template
(sha256 `e9778714d505f3dd04d44db4394024c5fab5bf6554fc9faa3cdf9cf776b63bb9`)
and the shared Terra/Luna template
(sha256 `78a2fc84e1bffa421d865c1a2ade4185d3d33ef38e6a15157f0ff1a89b7d52ec`)
remain in the unversioned files.

The bare `gpt-5.6` alias is intentionally not mapped here. Authoritative Codex
catalog discovery publishes only the three explicit family IDs, so the bare
alias falls through to the `.*` fallback row in `codex_developer_messages`.

## GPT-5.5 and GPT-5.4 refresh notes

Upstream commit `c18277043e52ff4a81fdf2f039ddef85e3a6fd3e` (2026-09-11,
#44930 "Embed friendly instructions in bundled GPT-5.4 and GPT-5.5") removed
the `{{ personality }}` placeholder and embedded the friendly personality
directly in the `gpt-5.5` and `gpt-5.4` templates. The refreshed templates
were imported on 2026-09-14 as `instructions_default.20260911.md` (plus the
raw template/variables files) from commit
`e9633d7a0226eac91c7a791dc4f92cf8f25df2ae`.

- `gpt-5.5` refreshed template: 21459 chars, sha256
  `2351631dfc5644dc5a45eaaca4139475bd02810ee6cb792d058b551559b3242e` —
  byte-identical to the pre-existing `base_instructions.md` (the
  friendly-embedded April 2026 text).
- `gpt-5.4` refreshed template: 15296 chars, sha256
  `f8c4032f78fdb19b46f468239c5dc757f745fbb10520e64e1e4afbf747e52fb8` —
  friendly-embedded with updated file-reference rules.

The `default` personality rows now point at the dated files, so the default
instructions for these models are the friendly-embedded text, matching
upstream. The `friendly` and `pragmatic` rows keep pointing at the retained
`instructions_friendly.md` / `instructions_pragmatic.md` files, which
upstream no longer publishes updates for.

## Runtime selection notes

In Codex, the instructions are rendered by logic equivalent to:

- If `model_messages.instructions_template` exists: use it (with placeholder substitution).
- Otherwise: fall back to `base_instructions`.

Codex can also intentionally drop `model_messages` and use `base_instructions` if:

- A caller supplies an explicit `base_instructions` override in config.
- The personality feature is disabled.

Those behaviors are implemented in Codex CLI code (not in this repo).

## License

Copyright 2026 Dynamic Programming Solutions Kft.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

<http://www.apache.org/licenses/LICENSE-2.0>

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
