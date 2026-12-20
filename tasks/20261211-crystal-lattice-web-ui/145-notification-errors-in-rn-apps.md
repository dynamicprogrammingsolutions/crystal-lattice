# Error notifications in the desktop and mobile apps, corrected

The React Native desktop and mobile apps do not show an error as an error
today. This task finds what is wrong in each, against the contract, and
corrects it, so that all three frontends behave the same.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/140-notifications.md

## Requirements checklist

- [ ] In the desktop app (`desktop/crystal-lattice-control-desktop-rn`) and
  in the mobile app (`mobile/crystal-lattice-control-rn`), an error is shown
  as an error notification: with its level, its text, and the action that
  follows it, and it stays until the user dismisses it.
- [ ] What is corrected follows the same contract the web UI follows, and a
  notification that is not an error is shown as before.

## Open questions

- **Q1 — What is wrong today.** The user's words say the error notifications
  should be corrected in the desktop and mobile apps, not how they fail.
  Recommended: the first step reads both apps against the contract and lists
  each defect with the evidence, and the user confirms the list before
  anything is changed.
- **Q2 — Where the fix lives.** In an app, or in the shared RN components
  both use (`packages/frontend-rn-components/src/notifications/`)? A change
  to a shared package is a checkpoint that waits for the user.

## Supporting details

- **Fact.** The request, in the user's words: "notifications (and error
  notifications should be corrected in desktop/mobile as well)".
- **Fact.** The contract both apps and the web UI read:
  `plugins/docs/notifications-and-action-displays.md`.
- **Fact.** These two apps are outside the rest of this task, which is about
  the web-based UI. They have their own guidance (`AGENTS.md` of the mobile
  app, `README.md` of the desktop app), which is read before anything in
  them is changed.
- **Assumption.** Until Q1 is answered, nothing is known about the defect
  beyond the user's sentence. No behavior is invented here.

## Execution plan

Status: Draft

Find first, then correct. Nothing is changed in either app before the user
has seen the list of defects.

- [ ] 1. Read the guidance of both apps and the contract. Read how each app
  shows a notification today, and its tests.
- [ ] 2. Try each behavior of the contract about errors in both apps, and
  write down each defect with how it was seen.
- [ ] 3. The user confirms the list.
- [ ] 4. Correct each defect at its cause, in an app or in the shared
  components (Q2), with a test for each that fails before the correction.
- [ ] 5. The documents of what was changed.

Human checkpoints: after step 2, the list of defects (step 3); before step
4, if the cause is in a shared package (Q2).

### Implementation decisions and open questions

- A test for a defect in a React Native app mocks native packages at their
  public boundary, as the repository's testing principles say.
- If a defect is in the contract itself, and not in an app, it is reported
  and not corrected here.

### Documentation

- The notes of an app whose behavior changed, in the app's own documentation.
- The main task, with the list of what was corrected.

### Task checklist

- [ ] The list of defects, with evidence, confirmed by the user
- [ ] A test for each defect that fails before the correction and passes after
- [ ] The corrections
- [ ] The documents of the apps changed

### Requirement verification

| Requirement | Evidence |
|---|---|
| An error is shown as an error in the desktop app, and stays | A test in the desktop app for each defect listed, run after the correction |
| The same in the mobile app | A test in the mobile app for each defect listed |
| A notification that is not an error is shown as before | The existing tests of both apps pass unchanged |

## Found while testing (2026-12-20)

The mobile app's connection has no limit on an attempt and no way to stop
one, like the web UI had not: a server that accepts the connection and never
answers keeps "Connecting" for good. The web UI ends an attempt after ten
seconds and offers "Stop" (`FUI-045`). Whether to bring the same to the
mobile and desktop apps is a candidate for this task, to be confirmed with
the user.

