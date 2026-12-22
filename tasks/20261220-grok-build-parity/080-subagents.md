# Subagents and delegation

Let the model delegate work through `Task`, with role-specific context and a result that can be used or followed up in the parent session.

## Requirements checklist

- [ ] Each supported child receives the appropriate instructions, context, tools and permissions for its role.
- [ ] Foreground and background delegation deliver the agreed output, identity, completion and resumption behavior to the parent.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/040-shell-and-background-execution.md, tasks/20261220-grok-build-parity/050-system-instructions-and-context.md

## Evidence and dependencies

This capability uses the job lifecycle and `Await` from shell execution, plus contextual rendering for the child. It owns the link between a child job, completion reporting and the parent’s next request.

Compare `delegation-chat.json` and `child-chat.json`. The unified `explore` child received 16 schemas, including editing functions, and a role reminder. The result included a resumable ID. Only `explore` was exercised on unified. The description also lists `generalPurpose` and `best-of-n-runner` and asks for a type even though the schema makes it optional. Resolve role permissions, lifetime, interruption and resumption from further evidence.
