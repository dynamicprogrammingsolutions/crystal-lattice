# Session settings show resolved values, provenance and an explicit default

Session settings (desktop window, mobile modal) display "None" for any value that
is not a plain key in the agent's base config — including values produced by
`$variants` rules such as `reasoning_context: "all_turns"` for GPT-5.6+ — because
the UI derives current values from the unresolved base config. Requests do send
the resolved values, so the UI misreports what will be used. The settings UI also
cannot express "use the plugin/provider default for this session" when the agent
config pins a value (`reasoning_effort: high` vs catalog default `low`): Reset only
deletes the override, and "None" is a placeholder, not a state.

This task makes the UI show the server-resolved effective value with honest
provenance, gives non-nullable keys an explicit "default for this session" state
(override `null`, shown as the plugin default), lets plugins declare `null` as a
real value (`nullable`) and their own unset-defaults, and updates the affected
documentation and tests.

## Requirements checklist

- [x] R1. Every session setting shows the value a request would use when the key
  is not explicitly overridden, taken from a server-resolved effective config
  computed with the request path's own resolver (base + the session's current
  overrides as selector + all `$variants` rules). Example: `reasoning_context`
  shows `all_turns` for gpt-5.6/6.1/6.2 agents, and after Reset returns to it.
- [x] R2. `GET /sessions/{id}/config/base` keeps its meaning (unresolved base
  config); the effective config is exposed by a separate session endpoint.
- [x] R3. Provenance is shown per setting: session override, agent config
  (explicit base value that is also the effective value), rule (effective value
  produced or changed by a `$variants` rule), default (plugin or schema default).
- [x] R4. No model special-casing anywhere: resolution is generic over any key a
  rule's `$when` references, and derived values refresh after any override change
  (the controller already reloads on `session_overrides_updated`).
- [x] R5. `null` handling is declared, not guessed. For keys without `nullable`,
  a `null` base/override value is treated as unset and displayed as the plugin
  default (element `default`) → schema default → none, tagged default. A plugin
  may declare `nullable: true` on its UI element (config-schema entry as
  fallback); then `null` is a real value displayed as "None" tagged as a session
  value, and selects offer a real "None" option. `nullable` affects display and
  controls only — never what is sent (plugin code keeps deciding what `None`
  means) and never what the server accepts.
- [x] R6. Non-nullable keys get a "Use default" action that stores the override
  `null` (masking the inherited value for this session); it is shown exactly when
  the current state is inherited (config/rule), and Reset (unchanged: deletes the
  override) is shown whenever an override exists, so the two buttons never appear
  together. Nullable keys get no "Use default".
- [x] R7. Plugins declare their own unset-defaults on UI elements: the OpenAI
  Responses reasoning extension sets `default: "auto"` for `reasoning_context`
  and `default: <catalog default effort>` for `reasoning_effort` (so "Use
  default" on `reasoning_effort` shows e.g. `low` tagged default).
- [x] R8. Both runtimes that render session settings (desktop window, mobile
  modal) get the new provenance tags, "Use default", and nullable "None" option.
- [x] R9. Request-time behaviour is unchanged: what is sent to providers, the
  semantics of a `null` override in `resolve_request_config`, the overrides PATCH
  API, and the terminal `/help config` output stay as they are.
- [x] R10. Documentation that describes effective-value resolution, UI element
  fields, or the session config endpoints is updated to the new rules.

## Decisions (approved in discussion, 2026-12-07)

- Do not change `/config/base` semantics and do not resolve in TypeScript; add a
  server endpoint that returns the effective config from the existing resolver.
- Do not stamp `default = effective value` in plugins (conflates default and
  effective; ignores overrides). Plugins declare only their own unset-default.
- "Use default" is a button next to Reset, not a select option: a state among
  values would be ambiguous with pinning the default value itself.
- `null` ≡ unset is the default interpretation; `null`-as-value is opt-in per
  plugin via `nullable`. Today no settings plugin uses `null` as a value (the
  `"default": None` entries found are tool-parameter schemas / "no default").
- `reasoning_effort` and `reasoning_context` are not nullable; the `reasoning_context`
  select lists `auto / current_turn / all_turns` only (no "None").

### Open implementation questions (local, resolve while planning/executing)

- Tag wording for the new sources (`rule`, `session`) in the desktop/mobile tag
  renderer; current labels are `config` and `default`.
- Whether to add the plugin defaults to the config-schema entries as well (only
  affects the terminal `/help config` "schema defaults" column). Recommendation:
  yes for consistency, since schema `default` is display-only for config keys.

### Interface decision (2026-12-07, user)

- `getSessionEffectiveConfig` is **required** on `AgentBackend`, and
  `getSessionApplicationUiSchema` becomes required too: the settings frontends
  depend on both for correctness, so a backend without them must not compile
  rather than silently render stale values. The controller drops its
  `typeof === 'function'` fallback for the application UI schema and has no
  fallback for the effective config (a defensive runtime error only).
- Fact that limits what "required" buys: every settings-related fake is an
  `as AgentBackend` **cast** (59 casts across desktop/mobile/packages vs 10
  annotated literals, 0 `satisfies`), and casts bypass missing-property
  checking. A required method therefore does not make the compiler find stale
  fakes; they would fail at runtime instead. This task converts the 12
  settings-related fakes (listed in Supporting facts) to `satisfies
  AgentBackend` so the contract is compiler-checked where it matters, and adds
  the two methods to them. The remaining ~47 casts are a separate cleanup.
- One production cast exists
  (`mobile/.../embeddedRuntime/EmbeddedRuntimeSettingsModal.tsx`); check whether
  that object is a partial backend used by the settings modal and type it
  properly if so.
- No version bump: every workspace package is `0.0.0` and consumed through
  `file:` dependencies, so the breaking change is internal to the monorepo.

## Supporting facts

- Base config carries `$variants` unresolved; `resolve_request_config` evaluates
  rules with `selector = base + overrides` and strips `$variants`
  (`core/python/agent_app/config.py:1138-1166`, verified: `codex-openai` →
  `reasoning_context` absent in base, `all_turns` at request time for
  gpt-5.6/6.1/6.2, absent for gpt-5.5).
- A matching rule is deep-merged over the base, so it overrides an explicit base
  value (verified: base `reasoning_context: "current_turn"` → effective
  `all_turns`; `config_variants.py:300-337`). The UI must therefore display the
  effective value even for keys present in base, and tag `rule` when the effective
  value differs from base or the key is absent from base.
- `AgentApplication.resolve_effective_config(base_config, session, overrides)`
  (`application_future.py:1321`) is the request path's resolver; the server
  already wraps it as `_effective_session_config` (`server.py:261`).
- `GET /sessions/{id}/config/base` returns the raw base config
  (`server.py:1015-1037`); `/sessions/{id}/ui-schema` passes the variant-resolved
  config to plugins (`server.py:948`); `config/schema` returns plugin schema
  entries copied whole, so extra fields such as `nullable` survive
  (`core.py:3045-3070`).
- Frontend resolution today: `resolveValue` in
  `packages/frontend-sdk-react/src/sessionSettings/logic.ts:84-200` — override →
  base (presence-based, so `null` shows as "None" tagged config) → `config_path`
  → element default → schema default; sources `override|config|ui_default|schema_default|none`,
  tag labels `config|default|null` (`types.ts:5-7`).
- Controller: `SessionSettingsController.load()` fetches ui-schema,
  application ui-schema, overrides, config schema and base config together
  (`sessionSettingsController.ts:227-252`); `deleteOverride` removes the key
  (`:343`), `patchOverride` stores any value incl. `null` (`:285`); the SDK
  emits `session_overrides_updated` invalidation after override updates
  (`restBackend.ts:765`) and the controller reloads everything.
- Server `PATCH /sessions/{id}/overrides` accepts any JSON value including `null`
  (`server.py:1296-1345`); `resolve_request_config` lets `null` win over base.
- Desktop: `SessionSettingsWindow.tsx` — select placeholder "None" (`:538`),
  picking it calls `revertToDefault` (`:544-549`) → `deleteOverride`; Reset shown
  when `hasOverride` (`:502-519`); tags `config|default` (`:242-247`). Mobile:
  `SessionSettingsModal.tsx` (1377 lines) has its own renderers with the same
  tag/Reset pattern (`:395-418`, `:494-509`, `:548`). `SessionSettingsHost.tsx`
  (frontend-sdk-react) is only a host; there is no shared default renderer.
- Reasoning extension UI: `openai_responses_reasoning_extension.py:140-240` —
  effort select without `default` (description via
  `setting_default_description(controls.default_effort)` says "Codex catalog
  default: low. Leave unset to use the provider default."), context select
  `auto/current_turn/all_turns` without `default`; `_normalize_reasoning_config`
  (`:242-282`) treats `auto`/unset/None identically (no `context` injected).
- `AgentBackend` fakes/harnesses implementing `getSessionBaseConfig`:
  desktop `__tests__/SessionDisplayFollowupDialog.test.tsx`,
  `src/testing/Desktop{RichSessionUi,TranscriptRangeNavigation,WebsiteVisual}Harness.tsx`;
  mobile `__tests__/Session{ChatScreenRangeFallback,BrowserAuthUi,DisplayFollowupDialog}.test.tsx`,
  `__integration__/OpenAIAuthentication.realBackend.integration.test.tsx`,
  `src/testing/Mobile{RichSessionUi,TranscriptRangeNavigation,WebsiteVisual}Harness.tsx`;
  `packages/frontend-sdk/src/integration/__tests__/backend.anthropic-rich-ui.integration.test.ts`.
- Existing tests in the area: `application/python/tests/test_agent_terminal_app_server.py`
  (`test_get_session_base_config_returns_mapping` ×2 at 1276/1555 — pre-existing
  duplicate, `test_get_session_config_schema_exposes_known_keys` ×2 at 1213/1245,
  overrides round trips at 1406/1452); `packages/frontend-sdk/src/sessionSettings/sessionSettingsController.test.ts`
  (load/cache/patch/coercion); `packages/frontend-sdk-react/src/sessionSettings/logic.test.ts`
  (precedence, nested path, defaults, disabled); desktop
  `__tests__/SessionSettingsWindow.test.tsx` (3 tests); mobile
  `__tests__/SessionSettingsModal.test.tsx` (11 tests); reasoning extension UI
  tests in `plugins/openai_responses/tests/` (unit files for extension UI
  elements).

## Implementation Notes

- 2026-12-12: plan approved. Working tree at start: 82 tracked files modified by
  unrelated in-progress work (bridge login, Android browser auth, Claude tools
  investigation, and a large parallel follow-up on `plugins/openai_responses/*`).
  Overlap with this feature's files: `application/python/agent_terminal_app/server.py`
  (+5 lines in `_on_startup`, ~line 362) and `plugins/docs/ui-elements.md` (+15
  lines near line 805) — both far from this feature's regions (config routes
  ~1015; "Common fields"/"Effective value resolution" 141-176), so the feature
  can be committed separately with hunk-level staging (`git apply --cached`) or
  after those changes are committed. None of the 12 fakes/harnesses, the other
  feature files, or the three application docs are modified. Verification runs
  will include the unrelated uncommitted changes; attribute failures carefully.
- Implementation (2026-12-12): `getSessionApplicationUiSchema` was already
  required on the interface; the controller's `typeof` guard was removed. The
  12 fakes are partial objects cast with `as unknown as AgentBackend`, so
  `satisfies AgentBackend` is not applicable without implementing the whole
  interface; they gained `getSessionEffectiveConfig: async () => ({})` (with an
  empty effective config the resolution falls back to base values, so existing
  fixture behaviour is unchanged). The embedded-runtime modal's cast feeds
  application actions only, not session settings — left as is. Schema-entry
  defaults were not added (UI element defaults suffice; `/help config` unchanged).
  `resolveValue` falls back to the plain base value when the effective config has
  no entry for a key, which keeps server-settings forms (no effective config)
  working. Plugin `default` values are display-only and documented as such.
- Verification: server route test + existing base/override route tests pass;
  frontend-sdk 437 tests, frontend-sdk-react 31 tests pass; SDK backend
  integration test through the real `RestAgentBackend` passes against the local
  server (exercises the new endpoint); desktop settings-window (4) and followup
  tests, mobile settings-modal (12) and the three session tests pass;
  `tsc --noEmit` clean for frontend-sdk-react, desktop and mobile (frontend-sdk
  shows only pre-existing test-file typing errors, none in touched files);
  reasoning extension unit tests 90 pass; ruff findings in `server.py` and the
  server test file are pre-existing duplicates/E402/F401/F841; black applied to
  the server test file only.

## Execution plan

Status: Approved (2026-12-12)

### Design

**Server.** Add `GET /sessions/{session_id}/config/effective` returning
`{"config": app.resolve_effective_config(base_config, session)}` through the
existing `load_session` + `_effective_session_config` helpers — identical to what
a request sent right now would resolve. No new resolution logic. `$variants` is
already stripped from the result; the endpoint returns the same key set as
`/config/base` (same exposure class).

**SDK (`packages/frontend-sdk`).**
- `AgentBackend.getSessionEffectiveConfig(sessionId)` — required;
  `getSessionApplicationUiSchema` becomes required as well (Interface decision);
  `RestAgentBackend` implements the new one with
  `GET /sessions/{id}/config/effective`.
- Controller state/cache gains `effectiveConfig: Record<string, unknown>`,
  fetched in the existing `Promise.all`; no fallback branch for a missing method
  (defensive runtime error only), and the `typeof === 'function'` check for the
  application UI schema is removed.
- The 12 settings-related fakes are re-typed with `satisfies AgentBackend` and
  gain both methods. No `packages/frontend-sdk/src/index.ts` change: new fields
  extend already-exported interfaces (`UiSchemaElement`, `ConfigSchemaEntry`,
  `AgentBackend`).

**Settings model (`packages/frontend-sdk-react`).**
- `SessionSettingSource` adds `'rule'`; tag labels add `'rule'` and `'session'`
  (override) — exact wording per open question.
- `UiSchemaElement`/`ConfigSchemaEntry` gain `nullable?: boolean`; items gain
  `nullable` and `pluginDefault` (element default, else schema default).
- `resolveValue` order:
  1. override present and not `null` → value, source `override` (tag session);
  2. override present and `null` → if `nullable`: value "None", source override;
     else plugin default → schema default → none, source `default` (tag default);
  3. no override → `effective[key]` not `null` → value; source `rule` if key
     absent from base or `effective[key] !== base[key]`, else `config`;
  4. `effective[key]` `null` or absent → if `nullable` and `null`: show "None"
     as value; else plugin default → schema default → none, source `default`.
  `hasOverride` keeps driving Reset; a new `canUseDefault = !hasOverride &&
  source in {config, rule} && !nullable` drives "Use default".
- Actions: `useDefault(key)` → `controller.patchOverride(key, null)`.
- `buildSessionSettingItems` passes `effectiveConfig` through; call sites updated.

**Runtimes.** Desktop `SessionSettingsWindow.tsx` and mobile
`SessionSettingsModal.tsx`: tag renderer learns `rule`/`session`; "Use default"
button beside Reset (shown per `canUseDefault`); selects add a real "None" option
only when `nullable` (kept out of the placeholder path otherwise). Both keep
Reset semantics.

**Plugin.** Reasoning extension: `default: "auto"` on the `reasoning_context`
  select and `default: controls.default_effort` on the effort select; optionally
  mirror both on the config-schema entries. No `nullable`.

### Steps

- [x] Server: add the effective-config route next to `/config/base`; cover with
  route tests (fixture config with a `$variants` rule and a session override).
- [x] SDK: required `getSessionEffectiveConfig` (and `getSessionApplicationUiSchema`),
  RestAgentBackend implementation, controller state/cache/load without fallbacks;
  update the controller test's fake backend and add load assertions; add a
  RestAgentBackend test if the suite has endpoint-level coverage patterns
  (otherwise covered by the integration test below).
- [x] Fakes: convert the 12 settings-related fakes to `satisfies AgentBackend`
  and add the two methods; check the one production cast in the mobile
  embedded-runtime settings modal.
- [x] frontend-sdk-react: types + `resolveValue` + items + `useDefault`; update
  `logic.test.ts` precedence cases and add new cases (rule vs config, null
  override → default, nullable, effective `null`, canUseDefault).
- [x] Desktop window: tags, "Use default", nullable "None"; extend
  `SessionSettingsWindow.test.tsx`.
- [x] Mobile modal: same; extend `SessionSettingsModal.test.tsx`.
- [x] Reasoning extension: element defaults (+ schema entries); extend its unit
  test to assert the defaults and that the context select has no "None" option.
- [x] Documentation updates (see Documentation).
- [x] Full verification (see below); update checkbox states and notes.

### Tests to update

- `application/python/tests/test_agent_terminal_app_server.py` — add
  `test_get_session_config_effective_resolves_variants_and_overrides` (rule-derived
  key, `null` override, model override changing a derived value; base endpoint
  unchanged). Do not touch the pre-existing duplicated tests.
- `packages/frontend-sdk/src/sessionSettings/sessionSettingsController.test.ts` —
  fake backend gains `getSessionEffectiveConfig` (typed with `satisfies`);
  assert it is loaded/cached and that the application UI schema is fetched
  without the `typeof` guard.
- `packages/frontend-sdk-react/src/sessionSettings/logic.test.ts` — rewrite the
  precedence case for the new order; add rule/config distinction, explicit-null
  override → plugin default, nullable "None", effective `null` ≡ unset,
  `canUseDefault` matrix.
- `desktop/.../__tests__/SessionSettingsWindow.test.tsx` — tags for rule/session/
  default, "Use default" visibility and `patchOverride(key, null)`, nullable
  "None" option, Reset unchanged.
- `mobile/.../__tests__/SessionSettingsModal.test.tsx` — same coverage for the
  modal.
- Reasoning extension unit test — `default` on both selects.
- The 12 settings-related fakes (desktop/mobile tests and `src/testing`
  harnesses) and `packages/frontend-sdk/src/integration/__tests__/backend.anthropic-rich-ui.integration.test.ts`
  gain the required methods; converting them to `satisfies AgentBackend` makes
  any further gap a compile error.

### New tests

- Server route test above (real app path through `load_session`).
- One integration test through the public HTTP API with the production
  `RestAgentBackend` + `SessionSettingsController`: a config with a `$variants`
  rule and a base-pinned key; assert the controller snapshot shows the rule value
  tagged `rule`, that `PATCH overrides {model: <non-matching>}` followed by
  reload drops the rule value to the default, and that `useDefault` stores `null`
  and the item shows the plugin default tagged `default`. Place next to the
  existing backend integration tests (gated like them).
- `logic.test.ts` cases listed above.

### Documentation

- `plugins/docs/ui-elements.md` — "Common fields": `default` = the plugin's own
  unset-default (display only), add `nullable`; "Effective value resolution":
  replace the base-config precedence with override → server-resolved effective
  (config/rule) → plugin default → schema default → none, the `null` rules, the
  provenance list, and the "Use default" state.
- `application/python/docs/configuration-variants.md` — "Effective-config
  ordering" (lines 64-82): state that the session settings UI displays the
  resolved values via `GET /sessions/{id}/config/effective` while `/config/base`
  returns the unresolved base, and that a `null` override masks base and
  variant values (plugin default applies).
- `application/python/docs/development/terminal-and-http-features.md` —
  "Configs" (lines 44-47): add the effective-config endpoint next to the
  base-config bullet.
- `application/python/docs/headless-agent-runs.md` — "Request-scoped settings"
  (line 215+): document `null` overrides (mask the inherited value; the plugin
  default applies) alongside the existing override example.
- No endpoint reference lists `/config/base` today (checked `application/python/docs`),
  so no other endpoint list needs the new route. `mobile/.../README.md` shows the
  `AgentBackend` shape only as `// ...`; no change. Desktop has no `AGENTS.md`;
  the runtime READMEs mention the settings modal without behaviour detail; no
  change unless the implementation changes documented behaviour.
- `packages/frontend-sdk-react/README.md` / `packages/frontend-sdk/README.md`
  do not document session settings today (checked); no change unless the
  implementation adds a section.

### Implementation decisions and open questions

- Decided: `getSessionEffectiveConfig` and `getSessionApplicationUiSchema` are
  required on `AgentBackend`; no controller fallbacks; settings-related fakes
  re-typed with `satisfies` (see Interface decision).
- Tag wording (`rule`, `session`).
- Schema-entry defaults for `/help config` (recommend yes).
- The "Use default" button placement in the mobile modal's row layout (beside
  Reset, same slot).
- Deferred (separate cleanup): the remaining ~47 `as AgentBackend` casts outside
  the settings-related fakes.

### Task checklist

(Tracked in Steps above; keep statuses current during execution.)

### Requirement verification

- R1/R3/R4: server route test (rule value present, changes with a model override,
  `config` vs `rule` tagging inputs) + controller/logic tests + the backend
  integration test through `RestAgentBackend`.
- R2: existing `/config/base` tests unchanged and passing; new test asserts base
  still lacks the rule-derived key.
- R5/R6: `logic.test.ts` null/nullable/canUseDefault matrix; desktop and mobile
  window/modal tests for "Use default" → `patchOverride(key, null)`, shown value
  and tag; Reset tests unchanged.
- R7: reasoning extension unit test; manual check in the desktop window that
  `reasoning_effort` shows the catalog default tagged default after "Use default".
- R8: desktop and mobile test files both cover the new controls.
- R9: application suite (`pytest application/python/tests -q`) and plugin suite
  (`pytest plugins/openai_responses/tests -q`) stay green without changes to
  request-path tests; manual `/help config` unchanged.
- R10: documentation diff review against the list above.

### Additional implementation verification

- `npm --workspace @crystal-lattice/frontend-sdk test`,
  `npm --workspace @crystal-lattice/frontend-sdk-react test`, desktop and mobile
  Jest suites for the two settings test files, plus the TypeScript typecheck of
  all three packages after the interface change (the `satisfies` conversions must
  compile); `ruff`/`black` on touched Python; `pyright` for the server module if
  types change.
- Manual: desktop settings for `codex-openai` (gpt-6.2-sol) shows `all_turns`
  tagged rule; switch model override to a non-matching model → reload shows
  `auto` tagged default; Reset restores `all_turns`.

## Completion Notes

- Outcome: session settings display the server-resolved effective value with
  provenance (session / config / rule / default); `GET /sessions/{id}/config/effective`
  added next to the unchanged `/config/base`; `AgentBackend.getSessionEffectiveConfig`
  is required and the controller loads it (no fallbacks); `null` is unset unless a
  plugin declares `nullable`; non-nullable inherited values offer "Use default"
  (override `null`, shown as the plugin default); desktop window and mobile modal
  implement the tags, the button and the nullable "None" option; the reasoning
  extension declares display-only defaults (`auto`, catalog effort).
- Requirement evidence: R1/R2/R3/R4 — server route test
  `test_get_session_effective_config_resolves_rules_and_overrides` (rule value
  appears with a model override, explicit override wins, `null` masks, base
  unchanged), `logic.test.ts` (rule/config, null override, nullable, fallback),
  `sessionSettingsController.test.ts` (loads/caches the effective config), SDK
  backend integration test through the real `RestAgentBackend`. R5/R6 —
  `logic.test.ts` null/nullable/canUseDefault cases; desktop
  `SessionSettingsWindow.test.tsx` and mobile `SessionSettingsModal.test.tsx`
  provenance/use-default/reset tests. R7 — reasoning extension unit tests
  (`default` on both selects, no "None" option). R8 — both runtime test files.
  R9 — application suite 682 passed / 1 skipped (128 deselected) with the
  request-path tests untouched; plugin reasoning tests 90 passed; frontend-sdk
  437, frontend-sdk-react 31 passed; `tsc` clean for the React package, desktop
  and mobile. R10 — documentation diff reviewed against the list.
- Deviations: `satisfies AgentBackend` not applied to the fakes (they are partial
  objects double-cast; the required method was added instead); schema-entry
  defaults skipped; `getSessionApplicationUiSchema` was already required.
- Human verification outstanding: the live desktop/mobile look (tag wording
  `rule`/`session`, the "Use default" button next to Reset) and the manual
  `codex-openai` check (`all_turns` tagged rule → `auto` after a non-matching
  model override → Reset) were not exercised in a running app.
- Deferred: converting the remaining ~47 `as AgentBackend` casts; a nullable
  plugin setting does not exist yet (the control path is covered by tests only).
