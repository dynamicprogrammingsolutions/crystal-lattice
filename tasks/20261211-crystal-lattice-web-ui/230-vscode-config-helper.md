# VS Code: configuration file helper

The configuration file of the platform is understood by the editor: what is
wrong in it is marked, what a key means is one hover away, what can be
written is offered, and a mixin opens the file it names.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: none among the subtasks. It rests on the platform's configuration code.

## Requirements checklist

- [ ] The configuration file is checked against what the platform accepts,
  and what is wrong is marked in the editor.
- [ ] What a key means is shown on hover, and what can be written is offered
  as the user types.
- [ ] A mixin is a link: following it opens the file it names.
- [ ] Completion is offered for the path of a mixin and for the name of an
  agent.

## Open questions

- **Q1 — Which files are the configuration.** The platform's file is named
  `config.json`, a name many folders have. Recommended: only a file at the
  places the platform reads one (the default configuration lives at
  `application/python/agent_terminal_app/default_config/config.json`), and
  the first step finds where a user's own file lives.
- **Q2 — Where the schema comes from.** Written by hand in the extension, or
  derived from the platform's own description of its configuration
  (`plugins/docs/config-schema.md`, `get_config_schema`)? Recommended: from
  the platform, so that there is one place to change; a change to how the
  platform exposes it is a checkpoint that waits for the user.
- **Q3 — What a mixin's path is relative to.** The file that names it, or the
  folder of the configuration. The first step reads it from the code.

## Supporting details

- **Fact.** The request, in the user's words: "Configuration file helper
  (something that understands the json schema, make mixins clickable,
  providing auto-completion, etc)".
- **Fact.** The configuration is JSON. It has mixins (`mixin_refs`,
  `mixin_merge`, `mixin_policy`), includes, placeholders, and variants:
  `core/python/agent_app/config.py`, `config_merge.py`,
  `config_variants.py`, and the loader in `application_future.py`.
- **Fact.** VS Code: an extension that contributes a schema for a pattern of
  file names gives that file validation, hover, and completion (the
  `jsonValidation` contribution of the manifest). A link in a document
  (`languages.registerDocumentLinkProvider`) and completion
  (`languages.registerCompletionItemProvider`) are in the stable surface of
  1.142.0.

## Execution plan

Status: Draft

Small, and apart from the rest: it changes nothing in the page.

- [ ] 1. Read how the configuration is loaded, and settle Q1 to Q3.
- [ ] 2. The schema, from the source chosen in Q2, contributed for the files
  of Q1.
- [ ] 3. Mixins as links.
- [ ] 4. Completion for the path of a mixin and for the name of an agent.
- [ ] 5. Tests, and a look in the editor.
- [ ] 6. The specification and the documents.

Human checkpoints: after step 1, Q2; after step 5, a look.

### Implementation decisions and open questions

- The JSON language service of VS Code can resolve a schema from the
  extension at the time a file opens, which lets the schema come from the
  platform rather than from a copy. Whether that is worth it is decided with
  Q2.
- The helper does not run the server.

### Documentation

- The README of the VS Code package (what the helper does and for which
  files).
- The platform's documentation of its configuration, if Q2 changes how the
  schema is exposed.

### Task checklist

- [ ] The schema contributed for the right files
- [ ] Mixins as links
- [ ] Completion for mixin paths and agent names
- [ ] Tests, and the look in the editor
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| What is wrong is marked | A test that opens a configuration with a key the platform does not accept, and finds it marked |
| Hover and completion | A test that finds the documentation of a key on hover, and a key offered on typing |
| A mixin opens its file | A test that follows a mixin and finds the named file open |
| Completion for mixin paths and agent names | A test that is offered the files of a folder and the agents of the configuration |
