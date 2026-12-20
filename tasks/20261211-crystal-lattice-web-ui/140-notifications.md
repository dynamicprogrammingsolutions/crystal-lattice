# Notifications in the web UI

What plugins have to say while the user is elsewhere in the UI: a
background operation, a session that needs the user, and an error. Each is
shown with its level, what it says, and what can be done about it, and is
not lost.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md, tasks/20261211-crystal-lattice-web-ui/120-pinned-actions.md

## Requirements checklist

- [ ] The notifications of plugins (of the application and of a session) are
  shown with their level, their text, and the actions that follow them.
- [ ] A notification that is updated under its stable key is shown once, as
  updated, and not again as new.
- [ ] An error is shown as an error, in a way that cannot be missed, and
  stays until the user dismisses it.
- [ ] A notification can be dismissed and expires as the contract says, and
  what is shown agrees with the server again after a reconnect.

## Open questions

- **Q1 — Where a notification shows in each shell.** In the page for every
  shell, or through what the platform has (a notification of VS Code, of the
  desktop application)? Recommended: in the page, because the actions that
  follow a notification are the plugins'; a platform's own is for what the
  platform itself reports, as VS Code did for a file that did not open.
- **Q2 — What the user sees first.** A list in a place that is always
  reachable, or each notification where it happens (in the session it is
  about)? Recommended: both, as the references do.

## Supporting details

- **Fact.** The request, in the user's words: "notifications (and error
  notifications should be corrected in desktop/mobile as well)". The
  correction in the other two apps is `145`.
- **Fact.** The contract (`plugins/docs/notifications-and-action-displays.md`):
  the notification record; application and session notifications; stable keys
  and updates; the operation-occurrence guard; background-operation
  heartbeats; notification UI effects; resolving a notification; dismissing
  and expiring; the tool notification sink; presentation; follow-up actions;
  the current dismissal behavior of the frontends; events and reconnect;
  failure and security boundaries; retention.
- **Fact.** The references: `packages/frontend-rn-components/src/notifications/`,
  and the mobile app's `GlobalDisplayLayer.tsx`.
- **Fact.** Plugins to run against: `dummy-application-notification-app`,
  `dummy-session-notification-app`, `sleep-prevention-app`.

## Execution plan

Status: Draft

The contract is long and precise, so the task starts by reading it into a
table of behaviors, and tests are written from that table. The UI is one
store of notifications fed by the events of the session and of the
application, and two places that show them.

- [ ] 1. Read the contract into a table: each behavior, with the test that
  will prove it. Settle Q1 and Q2.
- [ ] 2. The store: added, updated by key, resolved, dismissed, expired.
- [ ] 3. Reconnect: what is shown agrees with the server again.
- [ ] 4. Showing a notification, with its level and its follow-up actions.
- [ ] 5. Errors: shown as errors, kept until dismissed.
- [ ] 6. Tests against a real server with the plugins above.
- [ ] 7. The specification and the documents.

Human checkpoints: after step 1, the table of behaviors; after step 6, a
look, with an error shown.

### Implementation decisions and open questions

- An error is a level of the contract, not a case of the UI; what the task
  adds is that it is not missed and does not go away by itself.
- What `145` finds in the other apps may add behaviors to the table of step
  1; the two tasks read the same contract.

### Documentation

- The specification of the web UI: a requirement for notifications and for
  errors.
- The README of the shared UI.

### Task checklist

- [ ] The table of behaviors from the contract
- [ ] The store of notifications, with tests for each behavior
- [ ] The two places that show them, with tests
- [ ] An end-to-end test in each shell with a real server
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| Notifications are shown with level, text, and actions | A test against a real server with `dummy-application-notification-app` and `dummy-session-notification-app` |
| An update under a stable key is one notification | A test from the contract's section on stable keys |
| An error is shown as an error and stays | A test that makes the server report an error, which finds it shown as one and still there later, until dismissed |
| Dismissal, expiry, and reconnect | Tests from the contract's sections, the last one against a real server that reconnects |
