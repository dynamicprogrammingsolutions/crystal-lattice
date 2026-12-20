# VS Code: context in chat

The user adds what VS Code knows to a message: the selected code, a file,
and what else is at hand. VS Code collects it through what it offers an
extension; the plugin decides in what form the model receives it.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md, tasks/20261211-crystal-lattice-web-ui/035-markdown-rendering.md

## Requirements checklist

- [ ] In VS Code, context from the editor can be added to a message: at least
  the selected code and a file.
- [ ] VS Code provides the context through what it offers an extension; the
  page does not read the files of the workspace by itself.
- [ ] A plugin decides the form in which the context reaches the model.
- [ ] The early plugin that injects a file into a message works again with
  this context.

## Open questions

- **Q1 — Which kinds of context first.** Selection, file, the files that are
  open, the problems of a file, the changes of the repository, the last
  command of the terminal. Recommended: selection and file first; the others
  as each has a user.
- **Q2 — How context travels.** Inside the text of the message, by a marker
  the plugin expands (as the early plugin does with `@file:`), or beside the
  text, as an attachment of the session (`session-asset-attachments`)?
  Recommended: beside the text, because the text stays what the user wrote;
  this is a decision for the user, since it is what the plugins will build
  on.
- **Q3 — VS Code's own chat view.** A participant of Crystal Lattice there is
  possible with the stable API. Is it wanted, beside the view and the editor
  tab of today? Recommended: not in this task; recorded as a decision.
- **Q4 — What stopped working** in the early plugin, and with which
  configuration. Recommended: the first step finds it.

## Supporting details

- **Fact.** The request, in the user's words: "Adding context to chat (Note
  that we have an early plugin for that, but it stopped working. VS code
  would need to use platform features instead, while plugins may need to
  determine the actual format context is injected)".
- **Fact.** The early plugin: `plugins/feature-file-context`, "feature plugin
  providing `@file:` marker expansion and file completions", which depends on
  `GitPython` to respect `.gitignore`; one module
  (`src/feature_file_context/file_context_feature.py`) and a test file. It is
  registered as a feature plugin.
- **Fact.** VS Code 1.142.0, the build the tests use, has in its stable
  surface `vscode.chat.createChatParticipant`: a participant in VS Code's own
  chat view, given the prompt and the references the user added there, which
  streams back Markdown, anchors to code, file trees, progress, and command
  buttons. The user's VS Code is 1.151.0.
- **Fact.** The stable surface also has what collects context: the active
  editor and its selection, the folders of the workspace, finding files, the
  diagnostics of a language, and the tabs that are open.
- **Fact.** Open-source precedents: Continue has context providers named with
  `@` (`@File`, `@Code`, `@Current File`, `@Terminal`, `@Problems`, among
  others); Copilot Chat names them with `#` (`#file`, `#selection`); Cline
  and Roo Code offer an item of the editor's own menu that adds the
  selection to the chat.
- **Fact.** `plugins/session-asset-attachments` downloads the attachments a
  session owns.

## Execution plan

Status: Draft

Three parts: the plugin that injects the context, the form the context
travels in, and what VS Code collects. The form is decided first, because
the other two are written against it.

- [ ] 1. Find why the early plugin stopped working, with a test that shows
  it. Settle Q1, Q2, and Q4.
- [ ] 2. The form of the context, from the page to the plugin, and the
  plugin's injection of it.
- [ ] 3. The sources of VS Code: the selection and a file first, each added
  from where the user is (a command of the editor's menu, an item of the
  composer).
- [ ] 4. What the page shows of the context added, and the way to remove one.
- [ ] 5. Tests against a real server: the context reaches the model.
- [ ] 6. The specification and the documents.

Human checkpoints: after step 1, what stopped and the form of the context
(Q2); after step 5, a look.

### Implementation decisions and open questions

- A change to a plugin (`plugins/feature-file-context` or its successor) and
  to the SDK is on demand: step 2 waits for the user's answer to Q2.
- The repository's own extension for Git has no public API; what the
  "changes of the repository" could give is found before that kind is
  attempted (Q1).
- Q3 is recorded, not built.

### Documentation

- The specification of the web UI: a requirement for context in VS Code.
- The plugin's README, and `plugins/docs/feature-plugins.md` if a feature
  plugin gains a contract.
- The README of the VS Code package.

### Task checklist

- [ ] A test that shows why the early plugin stopped, and its correction
- [ ] The form of the context, written down
- [ ] The sources of VS Code, selection and file first
- [ ] What the page shows, and removing a context
- [ ] A test against a real server
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| Context can be added to a message | An end-to-end test in VS Code that selects code, adds it, sends, and finds it in the request the server received |
| VS Code provides it | The page makes no request for a file: the test's server sees one request, the message's, and the network fence of the suite holds |
| A plugin decides the form | A test of the plugin that receives the context and produces what the model is given |
| The early plugin works again | Its test passes with the new context, and the test that showed the failure passes |
