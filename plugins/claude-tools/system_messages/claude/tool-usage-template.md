# Using your tools

{{CMD_GUIDANCE}}

{{CWD_GUIDANCE}}

## Working with paths

- Treat the primary working directory from the environment section as the workspace root unless the user says otherwise.
- When a file-oriented tool requires an absolute path and the user provides a relative path, resolve it against the primary working directory.
- Read, Write, and Edit receive absolute paths. Glob and Grep may omit path to use the configured working directory.
- Parallelize independent calls; keep dependent operations in order.
