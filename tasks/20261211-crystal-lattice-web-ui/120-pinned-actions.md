# Pinned actions bar, with the platform's own actions

A bar of actions at each level: the connection, the session list, a session
list item, the session, a message, and the composer. It shows the actions
the plugins offer there, the ones the user pinned, and the actions a platform
adds of its own.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md, tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md

## Requirements checklist

- [ ] There is a bar of actions at each level: the connection, the session
  list, a session list item, the session, a message, and the composer.
- [ ] Each bar shows the actions the plugins offer at that level, and an
  action runs as the reference apps run it.
- [ ] The user chooses which actions are pinned, and the choice is kept.
- [ ] The actions a platform adds of its own appear in the same bars, beside
  the plugins' actions.

## Open questions

- **Q1 — What a bar is at the level of a session list item.** A bar of its
  own on each row, or the row's menu? Recommended: follow the references.
- **Q2 — The first actions of each platform.** Which ones come first on
  Web, Electron, and VS Code? Recommended: what each already does outside
  the bars (a new session, the message limit, opening the UI in an editor
  tab), so that nothing is offered twice.
- **Q3 — The result of an action.** Shown inside this task as a line, with
  the full display in `150`, or nothing until `150`?

## Supporting details

- **Fact.** The request, in the user's words: "pinned actions bar and it's
  application in connection, session list, session list items, session,
  message, composer - with platform-defined actions added as well".
- **Fact.** In the reference apps a pinned action is a stored choice: which
  actions sit in a bar, per key, with defaults and a way to move an old
  stored choice over (`mobile/crystal-lattice-control-rn/src/usePersistentPinnedActions.ts`
  returns `loaded`, `pinned`, `hasStoredPreference`, `setPinned`, and takes
  `initialPinned` and `migrateFromKeys`; the storage itself is a context).
- **Fact.** The contracts the bars rest on: `plugins/docs/ui-elements.md`
  defines session actions (`session_action`), message actions
  (`message_action`), session-list actions (`session_list_action`), and
  composer attachments; `plugins/docs/actions.md` defines triggered actions,
  non-mutating session actions, and the `session_list` trigger contract.
- **Fact.** The shared SDK's React bindings already carry parts of this
  (`usePluginActionDialog`, `sessionPlugins`, `applicationPlugins`), and the
  shared RN components have `actions/`, `sessionActions.ts`, and
  `localSessionActions.ts`.
- **Fact.** First-party plugins to run against: `session-actions-app`,
  `session-pinned-app`, `message-export-actions`, `dummy-action-display-app`.
- **Decision (2026-12-19, the user's):** a platform's own actions are added
  the way a platform replaces a component: composed where the app is
  mounted, through props and the map of components. There is no interface
  between a shell and the UI for each thing a shell may customize.

## Execution plan

Status: Draft

One shared component, the bar, and one place per level that fills it. The
shared SDK's bindings say which actions a plugin offers; the bar shows them;
a platform adds its own next to them.

- [ ] 1. Read the contracts and the references for each level, and settle
  Q1 to Q3.
- [ ] 2. The bar: the pinned actions, the way to change what is pinned, and
  the overflow for the rest.
- [ ] 3. The bar at each level, filled from the plugin contracts.
- [ ] 4. Running an action, with its inputs.
- [ ] 5. A platform's own actions, composed in each shell.
- [ ] 6. Tests against a real server with the first-party plugins above.
- [ ] 7. The specification and the documents.

Human checkpoints: after step 1, the design of the bars and Q2; after
step 6, a look in each shell.

### Implementation decisions and open questions

- Where a bar sits is the layout's: the desktop and the narrow layout place
  it each their way, as they place the views.
- Whether the bindings of the shared SDK need a change is found in step 1;
  a change there is a checkpoint that waits for the user.
- The result of an action is shown here only as far as Q3 says.

### Documentation

- The specification of the web UI: a requirement for the bar at each level
  and for a platform's own actions.
- The README of the shared UI (the bar and how a shell adds an action), and
  of a shell that adds one.

### Task checklist

- [ ] The bar, with tests
- [ ] The bar at each of the six levels, with tests against the contracts
- [ ] A platform's own actions in each shell that has one
- [ ] An end-to-end test in each shell with a first-party plugin
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| A bar at each level | An end-to-end test in each shell that finds the bar at the connection, the session list, a session list item, the session, a message, and the composer |
| Plugin actions are shown and run as in the references | Tests against a real server with `session-actions-app` and `session-pinned-app`, through the public backend |
| The user's choice of pinned actions is kept | A test that pins, quits, and opens again, and finds the choice |
| A platform's own actions appear beside the plugins' | A test in each shell that finds the platform's action in the bar, and a test that the shared UI alone offers none |
