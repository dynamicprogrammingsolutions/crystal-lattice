# File reading and search

Expose `Read`, `Glob` and `Grep` through the Grok Build profile so a model can locate and inspect project files.

## Requirements checklist

- [ ] The tools accept the agreed paths, ranges, patterns, filters and output modes and return the expected listings, matches and numbered content.
- [ ] Model-visible limits, truncation, missing files and other observed failures follow the selected client contract.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and recommendation

Compare `tools.json`, `headless-read.json` and `tool-results-chat.json`. The `Read` description advertises a pipe separator. The actual one-line read yielded `1→print("hello")` with a trailing newline. Unified `Grep` returned a `<workspace_result>` block with relative filenames. The earlier release added a count and used absolute paths.

Use the earlier Rust `read_file`, `grep` and observation tests to identify cases for comparison. Check `plugins/tool-compat-shared` for filesystem and path handling. The profile handles provider encoding, so preserve the observation text before serialization.
