# Saved state and message cache

The application remembers where it was: on a restart it returns to the open
connection and session, at the same place in the transcript, with the message
that was being composed. Messages already seen are shown at once from a
cache before the server answers.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md, tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md

## Requirements checklist

- [ ] On a restart, the application opens the connection and the session that
  were open, the transcript is at the same place, and the message that was
  being composed is there again.
- [ ] A message composed but not sent belongs to its session: it is there
  again when the session is reopened.
- [ ] Messages that were already seen are shown at once from a cache while
  the server is asked, and what the server answers is what stays.
- [ ] What is remembered is kept where each shell keeps what must survive a
  restart, as it keeps saved connections today.

## Open questions

- **Q1 — What else returns on a restart.** The page shown in the narrow
  layout? The editor tab in VS Code? The size of the window? Recommended:
  only what the first requirement names, and the rest as the inventory
  lists it.
- **Q2 — When the server cannot be reached at the start.** Show the cached
  transcript with the connection state of today, or wait? Recommended: show
  it, and say that the server was not reached.
- **Q3 — Where the cache lives.** In the shared UI, or in the shared SDK's
  React bindings, where the mobile and desktop apps could use it too?
  Recommended: the SDK bindings, because the references already keep a cache
  of messages. A change to the shared SDK is a checkpoint that waits for the
  user.
- **Q4 — What the cache keeps.** How many sessions, how many messages each,
  and what happens when a message is changed or deleted on the server.

## Supporting details

- **Fact.** The request, in the user's words: "If a connection and a session
  is open, the platform should remember that state and open the same session
  in the same position with the same composed message on restart. The last is
  part of the caching that is an important feature."
- **Fact.** The mobile app keeps a cache of messages keyed by server and then
  by session (`mobile/crystal-lattice-control-rn/src/cache/types.ts`,
  `useMessagesCache.ts`), and recovers a request that was pending
  (`chatRecovery.ts`: a send or a resend that did not finish). The desktop
  app shows a transcript once the cache is loaded (`ChatPane.tsx`,
  `restoreReady: messagesCacheHydrated`). The SDK's React bindings have
  `useHydrateControllerFromCache`.
- **Fact.** The core SDK has no cache of its own; the references keep theirs
  in the app.
- **Fact.** The web UI today: saved connections are kept through
  `adapters.storage`. Nothing else is kept: the open session, the place in
  the transcript, and the draft are lost when the page goes away.
- **Fact.** In VS Code a webview's own storage does not outlive it, so what
  is remembered has to reach the host's storage, as saved connections do.

## Execution plan

Status: Draft

Three pieces, in this order: the cache of messages, the saved place, and the
draft. The cache comes first because showing a transcript at once is what
the user waits for; the place and the draft are small once state is written
down somewhere.

The design, before the steps:

- **A record of where the user was**: the open connection, the open session,
  the place in each session, and the draft of each session. It is written
  through `adapters.storage` after a short pause, and read once at the start,
  after the saved connections are loaded.
- **A cache of messages**: what was loaded of each session, with its range.
  When a session opens, the cache is shown at once and the server is asked
  in parallel; the answer replaces the cache. A message changed or deleted on
  the server wins over the cache.
- **The place in the transcript** is a message, not a distance in pixels: on
  return, that message is at the same edge of the view as when the user left.

- [ ] 1. Establish what the references keep and how they reconcile it with
  the server, and settle Q3 and Q4.
- [ ] 2. The cache of messages, with its reconciliation.
- [ ] 3. The record of where the user was, written and read.
- [ ] 4. The transcript returns to its message.
- [ ] 5. The draft of each session, kept with the session.
- [ ] 6. Each shell: quit and open again (Electron, VS Code), reload (Web).
- [ ] 7. The specification and the documents.

Human checkpoints: after step 1, the design (Q3 is a change to the shared
SDK if it goes there); after step 6, a look.

### Implementation decisions and open questions

- A change to the shared SDK is on demand: the plan stops at step 1 until the
  user says where the cache lives.
- Q1, Q2, and Q4 are open; the plan proceeds on the recommendations above
  only once they are answered.
- The cache does not change what a request sends: it is what was shown
  already, kept to be shown again.

### Documentation

- The specification of the web UI: a requirement for what returns on a
  restart and for the cache, and the portable one if the behavior is the
  same for every frontend.
- The README of the shared UI, and of a shell whose behavior a user sees.
- The reference apps' own notes, if the cache moves into the SDK bindings.

### Task checklist

- [ ] The cache of messages, with tests of its reconciliation
- [ ] The record of where the user was, with tests of the round trip
- [ ] The draft kept with its session
- [ ] A transcript that returns to its message
- [ ] An end-to-end test in each shell: restart, reload, and open again
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| The connection, the session, the place, and the draft return on a restart | An end-to-end test in each shell that quits and opens again, and finds the session open at the same message with the draft in place |
| A draft belongs to its session | A test that opens two sessions, composes in both, and finds each draft with its session |
| Seen messages show at once, and the server's answer is what stays | A test against a real server that answers late, which finds the cached messages first and the server's version after |
| Kept where each shell keeps what must survive | The storage of the adapters is the only place written; a test that a fresh storage starts with nothing remembered |
