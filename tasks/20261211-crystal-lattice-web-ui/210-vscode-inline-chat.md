# VS Code: inline chat about a selection

The user selects code, asks about it with the agent of their choice, and
reads the answer beside the code.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md, tasks/20261211-crystal-lattice-web-ui/200-vscode-chat-context.md

## Requirements checklist

- [ ] From a selection in the editor, the user can ask about it without
  leaving the file.
- [ ] The agent that answers is the user's choice.
- [ ] The question and the answer are kept where the conversation of that
  session is.

## Open questions

- **Q1 — Answers only, or changes.** The user's words: "Inline Chat (Asking
  about specific code sections, agent selectable)". Does the first version
  only answer, or also propose a change to the selection, with a way to
  accept or reject it in the editor? Recommended: answers first; a proposed
  change is a task of its own once the answer is wanted.
- **Q2 — The way in.** An item of the editor's menu, a key binding, or both;
  and where the question is typed (a small field at the selection, the view,
  the editor tab).
- **Q3 — Which session.** The open conversation, or a new one for the
  selection. Recommended: the open one, since the answer is kept with it.

## Supporting details

- **Fact.** VS Code 1.142.0 has nothing in its stable surface for the
  overlay of its own inline chat: the file of its API does not mention it,
  and what a chat participant is given does not say where in the editor the
  user asked. An extension cannot put its question into that overlay.
- **Fact.** Open-source extensions do it their own way: the user selects
  code and invokes a command of the editor's menu; the question goes to the
  extension's own UI; a proposed change is streamed into the editor and
  shown as a difference to accept or reject, built on decorations of the
  editor (Roo Code's `DiffViewProvider`; Cline the same; Kilo Code has an
  open request for a difference shown before a change is applied).
- **Fact.** A difference of two texts can be shown with what VS Code offers
  every extension (a difference between two resources), and a text can be
  changed in an editor through a workspace edit.

## Execution plan

Status: Draft

The limits are known, so the task is a design before it is code: three ways
in, one prototype each, and the user picks.

- [ ] 1. Settle Q1 to Q3 with a small prototype of each way in, on paper or
  in code that is thrown away.
- [ ] 2. The way in: the selection becomes the context of a question
  (`200`), and the question is asked.
- [ ] 3. The answer, beside the code, and kept in the session.
- [ ] 4. The choice of the agent for this question.
- [ ] 5. Tests against a real server, in VS Code.
- [ ] 6. The specification and the documents.

Human checkpoints: after step 1, the choice among the ways in, and Q1;
after step 5, a look.

### Implementation decisions and open questions

- If Q1 says that a change is proposed and applied, that is a plan of its
  own, written after this one is done: it has its own risks (a change
  written into a file the user has open).
- Nothing here waits on an API of VS Code that is not stable.

### Documentation

- The specification of the web UI: a requirement for asking about a
  selection in VS Code.
- The README of the VS Code package (the command and its key binding).

### Task checklist

- [ ] The chosen way in, with its command
- [ ] The question with the selection as its context
- [ ] The answer beside the code
- [ ] The agent chosen for the question
- [ ] An end-to-end test in VS Code
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| A question about a selection can be asked from the editor | An end-to-end test in VS Code that selects lines, invokes the way in, asks, and finds the selection in the request the server received |
| The agent is the user's choice | The same test with two agents on the server, which finds the one chosen in the request |
| The question and the answer are with the session | The test finds both in the transcript of the session afterwards |
