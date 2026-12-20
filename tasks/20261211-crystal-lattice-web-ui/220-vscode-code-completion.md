# VS Code: code completion

The editor offers a completion as the user types, from a Crystal Lattice
agent the user sets for it. Nothing of it is kept as a conversation.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md

## Requirements checklist

- [ ] The editor shows a completion from a Crystal Lattice agent, as the
  user types, and the user accepts or ignores it as any completion of VS
  Code.
- [ ] The agent that completes is one the user sets for it.
- [ ] A completion is asked in a session that leaves nothing behind.
- [ ] Completion is off until the user turns it on.

## Open questions

- **Q1 — How a completion is asked of the model.** The user's words:
  "structured output or completion-specific model - need to see open source
  precedent of current best practice". This is decided in the first step,
  from what the server can do and from the precedents, and the user confirms
  it before anything is built on it.
- **Q2 — What code leaves the machine.** The text before and after the
  cursor is sent for each completion. Recommended: only from files of kinds
  the user allows, and never when the setting is off.
- **Q3 — How long a user waits.** A completion that arrives late is worse
  than none. Recommended: a budget found in the first step from the
  precedents, and a completion that arrives after it is dropped.

## Supporting details

- **Fact.** The request, in the user's words: "Code completion (specific
  agent set as default, using ephemeral sessions, structured output or
  completion-specific model - need to see open source precedent of current
  best practice)".
- **Fact.** VS Code has offered inline completions to extensions in its
  stable surface since 1.67 (`languages.registerInlineCompletionItemProvider`);
  it is in 1.142.0, the build the tests use.
- **Fact.** The practice of open-source completions: wait for a pause in
  typing (about half a second) before asking; keep what was asked for the
  same beginning of text, so that the next keystroke is not a new request;
  drop a request that a newer one replaces; and tell a completion that the
  user asked for by hand from one that came while typing.
- **Fact.** Open-source precedents to read: Continue (its completion is
  configurable: the delay, the kinds of files, and what is kept for the next
  request) and Tabby.
- **Fact.** What the platform's server offers for a completion that must be
  fast and leave nothing behind is not yet known; the first step finds out.

## Execution plan

Status: Draft

Research first, because the first requirement can be met in more than one
way and the choice is the user's.

- [ ] 1. Read how the server serves a request today, and how the precedents
  ask for a completion. Write down the ways, with their costs. Settle Q1 to
  Q3.
- [ ] 2. A session that leaves nothing behind, on the server's terms.
- [ ] 3. The provider of completions: the pause, what is kept, a dropped
  request.
- [ ] 4. What is sent: the text around the cursor, by the kinds the user
  allows.
- [ ] 5. The setting of the agent, and the way to turn completion on.
- [ ] 6. Tests against a real server, in VS Code.
- [ ] 7. The specification and the documents.

Human checkpoints: after step 1, the decision of Q1 (it may change the
server, or add a model); after step 6, a look at a completion in the editor.

### Implementation decisions and open questions

- A change to the server (an endpoint for completions, a model for them) is
  on demand: nothing is built before the user confirms the way chosen.
- The tests of a completion use a server that answers with a known text and
  a delay the test sets.

### Documentation

- The specification of the web UI: a requirement for completion in VS Code.
- The README of the VS Code package (the setting, what is sent, and how to
  turn it off).
- The server's documentation, if the server changes.

### Task checklist

- [ ] The ways written down, and one chosen by the user
- [ ] The session that leaves nothing behind
- [ ] The provider, with the pause, what is kept, and a dropped request
- [ ] What is sent, and the kinds allowed
- [ ] The setting of the agent, and completion off by default
- [ ] An end-to-end test in VS Code
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| A completion is shown as the user types, and can be accepted | An end-to-end test in VS Code that types, waits, and finds the completion in the editor, then accepts it |
| The agent is the one the user set | The same test with the setting naming an agent, which finds that agent in the request the server received |
| Nothing is kept | The test asks the server for its sessions before and after, and finds none more |
| Off until turned on | A test with the setting off, which types and finds that the server received nothing |
