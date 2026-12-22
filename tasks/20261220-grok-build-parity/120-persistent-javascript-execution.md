# Persistent JavaScript execution

Provide the `Execute` tool for stateful JavaScript cells and permission-controlled access to host operations.

## Requirements checklist

- [ ] Cells within a session can reuse bindings and return output or errors with the agreed foreground and background behavior.
- [ ] Workspace, command and integration operations use the approved host capabilities and isolation boundaries.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/040-shell-and-background-execution.md

## Evidence and design boundary

`execute-chat.json` shows a file read via `host.read` and a later evaluation of `greeting.length` returning 15. The tool describes top-level await, fresh shells through `host.run`, capability discovery, MCP access and background completion. The shell capability provides the command and job lifecycle. The existing MCP runtime can serve host calls directly, independent of Grok’s four named MCP functions.

Select the isolation model before running code. The advertised realm has no ambient filesystem, environment, process or network access. Host operations have independent permission checks. Investigate cancellation, limits, state lifetime and module loading. Reusable workflow orchestration belongs to the goals and workflows capability.
