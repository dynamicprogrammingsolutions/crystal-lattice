# Session and message footers

What plugins define under a message and in the status bar of a session: the
cost of a message, the tokens of the last reply, the state of a session.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/100-feature-inventory.md, tasks/20261211-crystal-lattice-web-ui/120-pinned-actions.md

## Requirements checklist

- [ ] Under a message, the fields a plugin defines for it are shown, from
  the message's own data, in the plugin's words.
- [ ] A session has a status bar with the fields plugins define for it,
  taken from the session's last reply.
- [ ] A footer follows its message or its session as either changes, and
  what a plugin hides by a condition is not shown.
- [ ] Where no plugin defines a footer, there is none.

## Open questions

- **Q1 — The footer of a session list item.** The user's words name "session
  and message footer": is a row's footer (fields of the session list, which
  the contract has as `session_list_field`) part of this task, or of the
  inventory's? Recommended: here if it is one component.
- **Q2 — The status bar in the narrow layout.** At the foot of the session
  page, or in the bar at the top? Recommended: the foot.

## Supporting details

- **Fact.** The contract (`plugins/docs/ui-elements.md`): a message footer is
  `ui_type == "message_footer"`, "per-message footer fields rendered under
  each message bubble", with `data` (a dotted path into the message object,
  as `metadata.total_cost`), an optional `template` in which `{{data}}` is
  replaced, an optional `condition`, and an optional `rich_ui` for a compact
  toggle or list and its placement. A status bar field is
  `ui_type == "status_bar"`, "persistent fields displayed in the status bar,
  typically derived from the last assistant message"; the fields are the
  same.
- **Fact.** Plugins that use it: `cost-tracking`, `duration-tracking`,
  `session-message-count-meta-app`, `session-timestamp-meta-app`,
  `session-status-app`.
- **Fact.** The references have the status of a request as a badge of their
  own (`SessionRequestStatusBadge`, `SessionRequestStatusIndicator` in the
  shared RN components).

## Execution plan

Status: Draft

One component that renders a field by the contract (the path, the template,
the condition), used in two places: under a message, and in the status bar of
a session. The elements come from the same place the bar of `120` takes the
actions from.

- [ ] 1. Read the contract for a footer and the references, and settle Q1
  and Q2.
- [ ] 2. The field: the path into the message, the template, the condition.
- [ ] 3. Under a message.
- [ ] 4. The status bar of a session.
- [ ] 5. Tests against a real server with the plugins above.
- [ ] 6. The specification and the documents.

Human checkpoint: after step 1, where the status bar sits in each layout.

### Implementation decisions and open questions

- The compact presentation of `rich_ui` is shown in its simple form here;
  its toggles and lists belong to `160` if they need more than a line.
- Q1 decides whether a row's footer is built here.

### Documentation

- The specification of the web UI: a requirement for each kind of footer.
- The README of the shared UI.

### Task checklist

- [ ] The field by the contract, with tests of the path, the template, and the condition
- [ ] The footer under a message
- [ ] The status bar of a session
- [ ] Tests against a real server
- [ ] The specification and the documents

### Requirement verification

| Requirement | Evidence |
|---|---|
| The fields a plugin defines are shown under a message | A test against a real server with `cost-tracking`, which finds the cost under the message |
| A session has a status bar with the fields defined for it | A test with `session-status-app` that finds the field after the first reply |
| A footer follows its message or session, and a hidden one is not shown | Tests that change the message and the session, and a plugin element with a condition that is false |
| No footer without a plugin | A test with no plugin of the kind, which finds no footer |
