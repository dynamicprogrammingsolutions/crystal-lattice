# Action result display and login actions

What an action returned, shown as the action meant it: a result in the
conversation, a form to fill, a dialog that follows up. And the actions that
log a user in, run from the UI to the end.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md, tasks/20261211-crystal-lattice-web-ui/120-pinned-actions.md

## Requirements checklist

- [ ] What an action returned is shown as the action defined it: a result in
  the conversation, an embedded form, or a dialog that follows up.
- [ ] A form an action embedded can be filled and submitted, and its result
  is shown in turn.
- [ ] The login actions of plugins run from the UI and end logged in; the
  steps that need the platform (a page in a browser, a callback) are
  provided by the shell.
- [ ] An action that fails is reported as an error notification.

## Open questions

- **Q1 — Which login flows first.** The first-party plugins with a login are
  `anthropic-auth-app`, `chatgpt-auth-app`, `bridge-auth-app`, and
  `cloud-agent-app`. Recommended: one provider login and the cloud agent,
  which exercise a browser login and a callback.
- **Q2 — The line with `040`.** `040` (web connections and delivery) owns the
  login to the bridge as a way to connect. This task owns what a plugin's
  login action shows and does. Recommended: that line, written into both.
  **Update 2026-12-26, the user:** a bridge sign-in has two levels, as a
  client to reach other servers through the bridge (`040`), and on behalf of
  the server the shell is already connected to on the same computer (the
  login action of `bridge_auth`, which this subtask owns the showing and
  running of). Where the second level appears in VS Code and Electron is
  `045-bridge-sign-in-levels-and-connection-types.md`'s. The line is settled
  when `045` is planned.
- **Q3 — A browser login on the Web shell.** A page in a browser cannot
  always open another page and come back. What the Web shell can promise is
  to be found before the first flow is chosen.

## Supporting details

- **Fact.** The request, in the user's words: "action result display and
  login actions".
- **Fact.** The contracts: `plugins/docs/actions.md` (generic display
  payloads, embedded display forms, follow-up action dialogs);
  `plugins/docs/application-plugins.md` (the return value contract, the
  relation of an action to a notification, and the pattern of a background
  auth flow).
- **Fact.** The references: `ActionResultInlineCard`, `ActionResultModal`,
  `ActionDisplayCard`, `ApplicationActionDialog`, and
  `applicationActionDialogRenderers.tsx` in the mobile app; the SDK's React
  bindings have `usePluginActionDialog` and `useDisplayFollowupDialog`.
- **Fact.** Plugins to run against: `dummy-action-display-app`,
  `dummy-action-display-form-app`, `generic-callback-app`,
  `dummy-mcp-auth-server`, and the login plugins named in Q1.

## Execution plan

Status: Draft

Two halves. The display of a result is built first, since the actions of
`120` need somewhere to show what they returned; the login flows follow, one
end to end before the next.

- [ ] 1. Read the contracts and the references for what an action returns,
  and settle Q1 to Q3.
- [ ] 2. A result in the conversation, and a dialog that follows up.
- [ ] 3. An embedded form: filled, submitted, and its result shown.
- [ ] 4. One login flow end to end in each shell, then the next.
- [ ] 5. Tests against a real server with the plugins above.
- [ ] 6. The specification and the documents.

Human checkpoints: after step 1, the design and Q2; after each login flow,
a look at it.

### Implementation decisions and open questions

- An embedded form is rendered from the plugin's description of it, as the
  configuration elements of `160` are; whether both are one component is
  decided in step 1.
- What a shell provides for a login is composed by the shell, as everything
  a shell customizes is.

### Documentation

- The specification of the web UI: a requirement for the display of a result
  and for login actions.
- The README of the shared UI, and of a shell that provides a step of a
  login.

### Task checklist

- [ ] A result in the conversation, and a follow-up dialog, with tests
- [ ] An embedded form that can be submitted
- [ ] Each login flow of Q1, end to end in each shell, with a test
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| A result is shown as the action defined it | Tests against a real server with `dummy-action-display-app`, through the public backend |
| An embedded form can be filled and submitted | A test with `dummy-action-display-form-app` |
| A login action ends logged in | A test of each flow of Q1 against a real server, in each shell |
| A failed action is an error notification | A test that makes an action fail, which finds the error shown as `140` shows one |
