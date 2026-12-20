# Feature inventory and order of implementation

A list of every feature the platform offers to a frontend that the web-based
UI does not have yet, with an order of implementation that starts from what
most affects usability. The inventory is the deliverable: it decides the
final order of `110` to `160`, and what is found later becomes a task of its
own.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md

## Requirements checklist

- [ ] The inventory lists every capability the platform offers to a frontend
  that the web-based UI does not have, found in the reference apps (mobile
  and desktop), the shared packages, and the plugin contracts, with the place
  each one lives at in the references.
- [ ] Each entry says what a user can expect of it, which shells it applies
  to, what it depends on, its size with the reason, and whether it is visible
  or given without asking (as the cache is).
- [ ] The order starts from the features the user named: footers of session
  and message; the bar of pinned actions at the connection, the session list,
  a session list item, the session, the message, and the composer, with the
  platform's own actions added; notifications; the display of action results
  and login actions; rich UI elements. Each position has its reason.
- [ ] What is given without asking is discovered, not only listed: a search
  through the references for what a user gets without asking for it.
- [ ] The order is applied to the task files: the numbers of `110` to `160`
  follow it, a feature found later gets a task file, and what is not to be
  built in this task is listed as deferred with its reason.

## Open questions

- **Q1 — What counts as one feature.** One capability a user can name (the
  cache, the bar of pinned actions), or one contract of the platform (one
  `ui_type`)? Recommended: what a user can name, with the contracts it rests
  on listed under it.
- **Q2 — The goal for the web UI.** Parity with the mobile app, or a
  selection? Recommended: the inventory is complete either way, and the
  deferred list makes the selection visible.
- **Q3 — Does the order need the user's approval** before a feature task
  starts? Recommended: yes, one look at the inventory and its order.

## Supporting details

- **Fact.** Where the capabilities of the references live:
  `mobile/crystal-lattice-control-rn/src` (screens and modules such as
  `chat`, `cache`, `attachments`, `settings`, `watchlistDrag`,
  `actionDeepLinkRouting`), `desktop/crystal-lattice-control-desktop-rn/src`
  (`chat`, `sessions`, `home`, `panels`, `windows`, `tabs`),
  `packages/frontend-rn-components/src`, and the hooks of
  `packages/frontend-sdk-react/src`.
- **Fact.** The plugin contracts: `plugins/docs/ui-elements.md` (configuration
  elements, message footers, status bar fields, session, message and
  session-list actions, session-list fields and filters, composer
  attachments), `plugins/docs/actions.md`,
  `plugins/docs/notifications-and-action-displays.md`,
  `plugins/docs/application-plugins.md`, `plugins/docs/config-schema.md`.
- **Fact.** First-party plugins demonstrate each contract, several under the
  name `dummy-` (a notification, a settings form, a rich config UI, action
  displays, a MCP auth server). They are the realistic counterparts for tests.
- **Fact.** Seen in the first pass, to be confirmed by the inventory: a cache
  of messages and the recovery of a pending request, drafts with attachments,
  the home workspace state, persistent pinned actions, session and server
  settings, snapshots, a session note, filters of the session list, switching
  the agent, ordering by a watchlist, deep links to an action, the status of
  a request, preferences of Markdown display, selecting code, the controls of
  a transcript range, and pinning a session.
- **Fact.** The first pass of the investigation of 2026-12-19, made before
  this task existed, is recorded under `## Inventory`. It is the starting
  point of this task and none of it is verified.

## Inventory

### First pass (2026-12-19): one reading, not verified

Made in one pass, before this task existed. The modules of the reference
apps and of the shared packages were listed, the headings of the plugin
contracts were read, and the features the user named were placed in an
order. Most of the files named below were not opened. It is kept here as the
starting point of this task.

**Nothing in it is verified.** Each size is a comparison with the Markdown
and link work, which was medium. Each "invisible today" is from the absence
of a component in the web UI, not from a test. Each "why here" is a first
reason, and may not hold.

**The order, as first proposed.** It became `110` to `160`, with `145` for
the two other apps.

| Order | Feature | Why here, as first proposed | Size, as first guessed |
|---|---|---|---|
| 1 | Saved state and message cache | Nothing else feels right if the session is lost on a restart | Medium |
| 2 | The bar of pinned actions: connection, session list, session list item, session, message, composer, with the platform's own actions | This is how every capability of a plugin becomes reachable | Large |
| 3 | Footers of session and message, and the fields of the status bar | Cheap once the bar of actions exists; plugins add them the same way | Small |
| 4 | Notifications, with error notifications corrected in the desktop and mobile apps too | Background work and failures are invisible today | Medium |
| 5 | The display of action results, and login actions | Needed by the plugins of authentication and of the cloud | Medium |
| 6 | Rich UI elements: forms, inputs driven by a model, the settings of the server and of a session | A large surface; worth it after the bar of actions | Large |
| 7 | Found along the way (below) | Each small on its own | Varies |

**Found along the way.** Each was seen as a module of a reference app, under
`mobile/crystal-lattice-control-rn/src` unless another place is named. None
was read in depth. Which of them is a feature of this task, and which is a
part of another, is for this task to decide.

- Attachments of a message and of the composer: `attachmentPicking.ts`,
  `messageAttachments.ts`, `components/AttachmentThumbnailStrip.tsx`,
  `components/ComposerAttachmentsManageModal.tsx`,
  `components/AttachmentViewerHost.tsx`; the plugin
  `plugins/session-asset-attachments`.
- The settings of a session and of the server:
  `components/SessionSettingsModal.tsx`, `components/ServerSettingsModal.tsx`,
  `components/GlobalSettingsModal.tsx`; `settings/`.
- Snapshots of a session, and a note on a session:
  `components/SessionSnapshotsModal.tsx`, `components/SessionNoteModal.tsx`;
  the plugin `plugins/session-archive-app`.
- Filters of the session list:
  `packages/frontend-rn-components/src/SessionListFiltersPanel.tsx`;
  `useSessionListFilters` in the SDK's React bindings;
  `plugins/session-main-search-app`, `plugins/session-ordering-buckets-app`.
- Switching the agent of a session: `components/AgentSwitchModal.tsx`;
  `plugins/feature-request-options`.
- Ordering by a watchlist, and pinning a session: `watchlistDrag.ts`;
  `plugins/session-pinned-app`.
- The status of a request: `components/SessionRequestStatusBadge.tsx`,
  `packages/frontend-rn-components/src/SessionRequestStatusIndicator.tsx`,
  `useSessionRequestStatuses` in the SDK's bindings; `plugins/session-status-app`.
- Preferences of the display of Markdown, and selecting code:
  `markdownRendererPreferences.ts`, `useMarkdownDisplayPreferences.ts`,
  `components/SelectableCodeBlock.tsx`,
  `components/SelectableMarkdownMessageContent.tsx`,
  `packages/frontend-rn-components/src/markdownDisplayPreferences.tsx`.
- The controls of a transcript range, and its edges:
  `components/TranscriptRangeControls.tsx`, `components/TranscriptEdgeButtons.tsx`,
  `transcriptRange.ts`, `transcriptAnchorStrategy.ts`.
- A message's own actions: `messageActions.ts`, `components/MessageActionsBar.tsx`.
- A deep link to an action: `actionDeepLinkRouting.ts`.
- The plugins of a session, listed: `components/SessionPluginsModal.tsx`,
  `packages/frontend-rn-components/src/SessionPluginsList.tsx`.
- An expanded composer: `components/ExpandedComposerModal.tsx`.

**Given without asking.** Seen, not read.

- The cache of messages (`cache/`), from which the desktop app shows a
  transcript (`desktop/crystal-lattice-control-desktop-rn/src/chat/ChatPane.tsx`).
- The recovery of a request that was pending: `chatRecovery.ts`.
- Drafts, with their attachments (the desktop app's `ChatPane.tsx`).
- The state of the home workspace: `homeWorkspaceState.ts`,
  `HomeWorkspaceContext.tsx`, `homeSessionPresentation.ts`; `home/` of the
  desktop app.
- Following new content, and where a transcript is anchored: `chatScroll.ts`,
  `invertedTranscriptScroll.ts`, `components/transcriptAnchorRetry.ts`.
- Windows, tabs, and panels of the desktop app: `windows/`, `tabs/`, `panels/`.
- Plugins that act without being asked: `plugins/sleep-prevention-app`,
  `plugins/session-title-app`, `plugins/summarize-range-app`,
  `plugins/message-export-actions`.

**Specific to VS Code**, from the same investigation. It is owned by `200`
to `230`, which hold the facts and the open questions; it is recorded here so
that the investigation is in one place.

| Feature | How open-source extensions do it | What was recommended | Complexity, as first guessed |
|---|---|---|---|
| Context in chat | Continue has context providers named with `@`; Copilot Chat names them with `#`; Cline and Roo Code offer an item of the editor's menu that adds the selection | Collect the context with what VS Code offers, pass it on as structured items, and let a plugin decide the form in which the model receives it | Medium |
| Inline chat | Roo Code and Cline keep out of the editor's overlay: the user selects code and invokes a command; a change is streamed into the editor with accept or reject | The overlay is not reachable by an extension in 1.142. Offer: select, invoke a command, ask in our chat with the selection attached | Medium to high |
| Code completion | About half a second of pause before asking; a result kept for the same beginning of text; a stale request dropped | The stable API of inline completions, a default agent set by the user, and sessions that leave nothing behind. Whether a model for completions or a structured answer is needed depends on the server, which was not examined | Medium to high |
| Configuration file helper | A schema contributed for a pattern of file names gives validation, hover, and completion | A schema for `config.json`; mixins as links; completion for the paths of mixins and the names of agents | Small to medium |

**Where the task files differ from this first pass.** For context in chat,
the first pass also proposed a participant of Crystal Lattice in VS Code's own
chat view, which the stable API allows. `200` starts from the view and the
editor tab, and keeps the participant as its open question Q3. To be settled
at the first checkpoint of `200`.

**What this task has still to verify.** Every row above, against the files
that give it; what else the references and the contracts hold, which this
pass did not see; the sizes; the reasons of the order; the dependencies
between the features; and whether one row is one feature or several.

## Execution plan

Status: Draft

The inventory is made by walking the references twice, once by what a user
sees and once by what the platform defines, and by writing down only what
was found, with its place. Nothing is built in this task.

- [ ] 1. Walk the references by surface: the home or workspace, the session
  list, a session, the composer, a message, and what is global. Collect each
  capability with the files that give it.
- [ ] 2. Walk the plugin contracts and the first-party plugins, and match
  each to what a frontend does with it: shown in the references, or in no
  frontend.
- [ ] 3. Search for what is given without asking: the cache, the recovery of
  a request, drafts, reconnect, deep links, ordering.
- [ ] 4. Verify and complete the first pass under `## Inventory`: each row
  against the files that give it, a row for each capability found in steps 1
  to 3, and the columns the second requirement asks for, with what the web UI
  has today.
- [ ] 5. Give the order with its reasons, starting from the features the user
  named.
- [ ] 6. After the look: apply the order to the task files, add a task file
  for a feature that has none, and list what is deferred and why.

Human checkpoints: after step 5, the user reviews the inventory and the
order (Q3); step 6 waits for that.

### Implementation decisions and open questions

- Where the inventory lives after this task: in this file, or moved under
  `packages/frontend-web-ui/docs/development/` once it is the reference for
  the follow-up tasks. Recommended: start here, move it if it grows past a
  table that can be read in one sitting.
- The order is a recommendation with reasons, not a schedule: sizes are
  estimates by comparison with what is built (the Markdown and link work was
  medium).
- The questions above (Q1 to Q3) are open until the user answers.

### Documentation

- The inventory, in this file. If it moves, the main task links to it.
- No user documentation changes: nothing is built.

### Task checklist

- [ ] The inventory table, complete for the references and the contracts
- [ ] The order, with the reason for each position
- [ ] The deferred list, with reasons
- [ ] The task files `110` to `160` follow the order, and a new feature has
  its task file

### Requirement verification

| Requirement | Evidence |
|---|---|
| Every capability is listed with its place | The table in this file; each row names the files in the references that give the capability |
| Each entry has what the user can expect, shells, dependencies, size with reason, visible or hidden | The columns of the table, with no empty cell |
| The order starts from the named features, each position with its reason | The order section; the user's confirmation at the checkpoint |
| What is given without asking is discovered | The rows marked hidden, each with the file that gives it |
| The order is applied to the task files | The `## Subtasks` list of the main task, and the numbers of the feature tasks |
