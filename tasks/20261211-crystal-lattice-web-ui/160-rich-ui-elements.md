# Rich UI elements

What plugins define for the user to fill and choose: settings forms with
fields of many kinds, inputs whose choices a model provides, and what shows
only under a condition. The server's settings and a session's settings are
reached through them.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md, tasks/20261211-crystal-lattice-web-ui/120-pinned-actions.md

## Requirements checklist

- [ ] The configuration elements plugins define are rendered from their
  description, and what the user enters is saved as the plugin expects.
- [ ] An element shows only under its condition, and an input whose choices
  come from a model offers them.
- [ ] The settings of the server and the settings of a session can be opened
  and changed.

## Open questions

- **Q1 — The boundary.** The contract also has fields of the session list,
  filters of the session list, and attachments of the composer. Which of
  those are built here and which the inventory gives a task of their own?
  Recommended: here only the configuration elements and the two settings;
  the rest where the inventory puts them.
- **Q2 — The presentation of `rich_ui`** (the compact toggle or list a
  footer may ask for): here, or in `130`? Recommended: here, once an element
  needs it.

## Supporting details

- **Fact.** The request, in the user's words: "rich UI elements".
- **Fact.** The contract (`plugins/docs/ui-elements.md`, 1866 lines): the
  element types and their aggregation and ordering; configuration elements
  (`ui_type == "config"` or omitted); conditional visibility and its
  operators; config-aware filtering; model-driven inputs; and the schemas of
  core and application plugins. `plugins/docs/config-schema.md` is what a
  plugin returns for its configuration.
- **Fact.** The references: `ServerSettingsModal`, `SessionSettingsModal`,
  `GlobalSettingsModal`, and `uiSchemaUtils.ts` in the mobile app; the SDK's
  React bindings have `useServerSettingsController`, `useServerSettingsForm`,
  `useSessionSettingsController`, `useSessionUiSchemaController`, and
  `useSessionApplicationUiSchemaController`.
- **Fact.** Plugins to run against: `dummy-rich-config-ui`,
  `dummy-settings-app`, `application-config-app`.

## Execution plan

Status: Draft

One renderer that walks an element's description, with one component per
kind of field. The first step lists the kinds the contract defines, and each
gets a test.

- [ ] 1. Read the contract, and list each kind of element and field with the
  test that will prove it. Settle Q1 and Q2.
- [ ] 2. The renderer and the fields, kind by kind.
- [ ] 3. Conditions, and inputs driven by a model.
- [ ] 4. The settings of the server, and of a session.
- [ ] 5. Tests against a real server with the plugins above.
- [ ] 6. The specification and the documents.

Human checkpoints: after step 1, the list of kinds and the boundary; after
step 5, a look at a settings form of a real plugin.

### Implementation decisions and open questions

- Whether the SDK's React bindings already do the saving (they have
  controllers and a form for the server settings) is found in step 1; the UI
  renders and calls them.
- A change to the shared SDK is a checkpoint that waits for the user.

### Documentation

- The specification of the web UI: a requirement for the configuration
  elements and for the two settings.
- The README of the shared UI.

### Task checklist

- [ ] The list of kinds, each with its test
- [ ] The renderer and a component per kind
- [ ] Conditions and model-driven inputs
- [ ] The settings of the server and of a session
- [ ] Tests against a real server
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| Elements are rendered and what is entered is saved | A test against a real server with `dummy-rich-config-ui`, which fills each kind and finds the value saved as the plugin expects |
| A condition hides, and a model provides choices | Tests with an element whose condition is false, and with a model-driven input |
| The two settings can be opened and changed | A test with `application-config-app` for the server, and with a session settings plugin for the session |
