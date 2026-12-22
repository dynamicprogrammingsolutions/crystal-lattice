# Claude Code integration for Crystal Lattice

Deliver two independently usable plugins and a reusable application lifecycle enhancement. A user can bring a Claude Code conversation into Crystal Lattice or run Claude Code directly as the configured provider. These workflows have different owners for conversation history.

## Requirements checklist

- [ ] **CL-1** Application plugins can customize message edits and deletions consistently across existing mutation entry points. Owner 010.
- [ ] **CL-2** A user can select a Claude Code session, import it independently, and continue it in Crystal Lattice with supported history intact and without replaying historical tools. Owner 020.
- [ ] **CL-3** A user can run Claude Code directly through a provider plugin and manage supported session operations without silently diverging from the history Claude Code continues. Owner 030.
- [ ] **CL-4** Each plugin is usable without the other. Claude-specific behavior stays in plugins and the `agent_core` conversation engine remains unchanged. Owners 010, 020 and 030 jointly.

## Goal and scope

An independent import creates a Crystal Lattice conversation and leaves the source alone. A direct provider session continues through the actual Claude Code executable. Keep the existing provider and application plugin model. The only proposed platform extension is generic application lifecycle handling in `agent_app` and its callers. No new execution framework, cross-provider migration system or live terminal synchronization is included.

## Open requirement questions

- For independent imports, which destination agents and transcript content must be supported? How should incomplete tool interactions appear and behave? See 020.
- For Claude-managed sessions, which historical mutations must work, what happens to the native source on deletion, and how should external changes and permissions be handled? See 030.
- The public lifecycle contract needs design approval in 010. Keep the distinction between ordinary in-place editing and editing followed by regeneration when resolving these questions.

## References

### Start here

1. `AGENTS.md` and `agents/TASKS-v7.md` explain repository ownership, planning and approval. The user approved creating these handoffs only. Execution needs separate approval.
2. `docs/development/documentation.md` and `docs/development/crystal-lattice-documentation.md` define traceable requirements, documentation ownership and evidence. Keep unapproved policy outside checklists.
3. `plugins/AGENTS.md`, `plugins/docs/index.md` and `plugins/docs/actions.md` identify the existing plugin types and action contracts. Use the children for capability-specific sources and limitations.

## Subtasks

- [ ] tasks/20261218-claude-code-integration/010-message-mutation-lifecycle.md
- [ ] tasks/20261218-claude-code-integration/020-claude-code-session-import.md
- [ ] tasks/20261218-claude-code-integration/030-claude-code-provider.md

## Supporting evidence

The feasibility work used Crystal Lattice `develop` at `230c19ba3`, synthetic conversations, temporary plugins, Python `claude-agent-sdk` 0.2.199, local Claude Code 2.1.346 and the SDK's bundled 2.1.352. Model responses came from a local simulated endpoint. The children record the relevant observations. They establish feasibility only. They do not prove shipped plugin behavior, hosted model acceptance, account eligibility or compatibility with every transcript. The temporary files are unnecessary for continuation.

## Execution plan
Status: Draft

010 owns the application contract for edits and deletions. Complete it before the two consumers. Then 020 and 030 may run in either order. Each owns its registration, configuration, interaction with the lifecycle and verification through the installed plugin. Neither child may rely on the other being installed. Keep all approval and execution tracking in these tasks.

### Implementation decisions and open questions

The plugin boundary and unchanged `agent_core` engine are approved constraints. Resolve each child's material questions with the user before committing to its contract. Update the affected checklists and plans after decisions. If a capability cannot be delivered inside those boundaries, present that specific issue before changing scope.

### Documentation

010 owns shared author guidance. Each plugin owns its usage, configuration and limitations. Refer to existing requirement IDs where relevant. No separate parent manual or new specification is authorized. The child plans identify the maintained documents to update during delivery.

### Task checklist

- [ ] Reassess the drafts against the checkout, resolve material questions and obtain execution approval for the work being started.
- [ ] Review 010's evidence and record the agreed lifecycle contract for both consumers.
- [ ] Track 020 and 030 independently, including unresolved scope and evidence for each requirement.
- [ ] Review joint constraints and record completion only when the owning checks pass.

### Requirement verification

| Requirement | Decisive evidence owned by the child |
|---|---|
| CL-1 | 010's mutation consistency check crosses each real entry point, lifecycle, persistence and reported result. |
| CL-2 | 020's import and continuation check crosses session discovery, import action, storage, reload and the next provider request. |
| CL-3 | 030's direct turn and native history checks cross Crystal Lattice, the executable, native transcripts and subsequent model requests. |
| CL-4 | 010 verifies generic behavior without Claude plugins. 020 and 030 each run their checks without the sibling plugin. Review the combined diff for the unchanged engine and plugin ownership. |
