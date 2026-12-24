# Compaction and session continuity

Keep long Grok Build sessions usable across context reduction and continuation.

## Requirements checklist

- [ ] After compaction or resumption the model retains the agreed task context, applicable instructions and usable tool history.
- [ ] Session reminders and context updates reach the intended turns without duplicating initialization or presenting runtime messages as human requests.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/050-system-instructions-and-context.md

## Evidence and recommendation

The initial context and instruction policy determine what a continuation must preserve. The original Rust `xai-grok-agent/src/compaction.rs` defines an 85% fallback and a 300-second generation budget. Memory flush and two-pass summarization are optional there. The recorded unified sessions were too short to establish these settings.

Investigate the selected release’s trigger, summary, retained tail, native provider items, recovery and memory policy. Existing compaction integrations such as `plugins/gemini-compaction-feature` and `plugins/gemini-compaction-app` illustrate the application boundaries. Their defaults are vendor-specific.
