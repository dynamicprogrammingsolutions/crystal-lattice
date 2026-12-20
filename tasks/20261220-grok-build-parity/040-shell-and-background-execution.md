# Shell and background execution

Run commands through `Shell` and let the agent observe foreground and background work through `Await`, terminal output and completion notifications.

## Requirements checklist

- [ ] The command lifecycle supports the agreed working directory, blocking interval, background transition, task identity, output limits, waiting and notification behavior.
- [ ] The model receives the applicable command instructions, including commit and pull request guidance, and accurate status, output and failure information.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and recommendation

`Shell` advertises a 30-second foreground default including startup, zero for immediate backgrounding, and optional output monitoring. `Await` also describes a timed wait without an ID. The observed `pwd` result started with `exit: 0`. The 40,000-character limit in the original release needs independent verification for unified. See `shell.txt` and `tool-results-chat.json`.

The shell description contains Git authorization, parallel inspection, branch history and `gh pr create` guidance. Reproducing that text does not authorize publishing a change.

See `plugins/docs/managed-background-processes.md` for the distinction between application-lifetime work and durable OS commands. Identify which job lifetime and notification guarantees are needed before choosing storage. Expose actual terminal locations to the context facility when available. The subagent capability owns connecting child jobs to the wait mechanism.
