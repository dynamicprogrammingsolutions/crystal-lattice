# Reconstruct the Grok Build coding environment in Crystal Lattice

Reproduce the instructions, tools, results and changing session context that shape Grok Build’s behavior over successive coding turns. The Codex and Claude integrations provide examples of the fidelity sought in Crystal Lattice. The December 19, 2026 investigation covers two distinct terminal releases. The proposed baseline is unified 2.0.25 on the Responses API.

## Requirements checklist

- [ ] **GB-1** A Crystal Lattice agent can perform coding work through the Grok Build model-facing tool contract, including the inputs, execution behavior and results of the agreed capabilities.
- [ ] **GB-2** The agent receives the Grok Build instructions and contextual information appropriate to the agreed environment, including changes to those instructions and capabilities as the session progresses.

The target is exact reproduction where observable. Record differences and evidence limits explicitly. The scope questions determine which capabilities belong in the first delivery.

## Scope questions

1. Which release, protocol, model and entry points define acceptance? The public Rust repository and the unified release represent materially different environments. Should the earlier version be a supported profile or a reference only? Should the profile support both Responses and Chat Completions?
2. Which capabilities beyond ordinary coding turns belong in the first release? Terminal suggestions, session titles and dashboard summaries can ship independently. Editor Tab, desktop-only workflows and cloud services have separate runtime needs and are outside the proposed terminal implementation.
3. Should users select an additional profile or should an existing default change? Which Crystal Lattice instructions and capabilities must remain present when they differ from Grok Build? Which user interfaces must support interactive questions, plans, notifications and approval?

## Subtasks

Numbers identify the suggested priority. Each child’s `Depends On` field lists its direct prerequisites. A child without that field can start independently. Profile selection, terminal suggestions and auxiliary inference are independent starting points.

- [ ] [tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md](010-agent-and-plugin-foundation.md)
- [ ] [tasks/20261220-grok-build-parity/020-file-reading-and-search.md](020-file-reading-and-search.md)
- [ ] [tasks/20261220-grok-build-parity/030-file-modification.md](030-file-modification.md)
- [ ] [tasks/20261220-grok-build-parity/040-shell-and-background-execution.md](040-shell-and-background-execution.md)
- [ ] [tasks/20261220-grok-build-parity/050-system-instructions-and-context.md](050-system-instructions-and-context.md)
- [ ] [tasks/20261220-grok-build-parity/060-skills-and-built-in-workflows.md](060-skills-and-built-in-workflows.md)
- [ ] [tasks/20261220-grok-build-parity/070-interactive-planning-and-coordination.md](070-interactive-planning-and-coordination.md)
- [ ] [tasks/20261220-grok-build-parity/080-subagents.md](080-subagents.md)
- [ ] [tasks/20261220-grok-build-parity/090-web-search.md](090-web-search.md)
- [ ] [tasks/20261220-grok-build-parity/100-mcp-integration.md](100-mcp-integration.md)
- [ ] [tasks/20261220-grok-build-parity/110-compaction-and-session-continuity.md](110-compaction-and-session-continuity.md)
- [ ] [tasks/20261220-grok-build-parity/120-persistent-javascript-execution.md](120-persistent-javascript-execution.md)
- [ ] [tasks/20261220-grok-build-parity/130-autonomous-goals-and-workflows.md](130-autonomous-goals-and-workflows.md)
- [ ] [tasks/20261220-grok-build-parity/140-feedback-drafts.md](140-feedback-drafts.md)
- [ ] [tasks/20261220-grok-build-parity/150-terminal-prompt-autocompletion.md](150-terminal-prompt-autocompletion.md)
- [ ] [tasks/20261220-grok-build-parity/160-auxiliary-inference.md](160-auxiliary-inference.md)

### Ownership and sequencing

| Parent outcome | Owning capabilities |
| --- | --- |
| GB-1 | Agent and plugin foundation owns selection, registration and provider serialization. File reading, modification, command execution, planning, delegation, web search, MCP, JavaScript, goals and feedback each own their tools through the next provider request. |
| GB-2 | The foundation owns request structure. System instructions and context owns the session prefix and trust rules. Skills, planning, delegation, compaction and goals own their respective changes to that context. Shell owns Git guidance and terminal state. Each tool owner supplies its descriptions. |
| Independent extensions | Terminal suggestions and auxiliary inference each own their separate requests and user-facing results. Neither gates the coding environment. |

The profile can load any available subset of capabilities. Each capability contributes only its own working tools, paths and instructions. In particular, workspace context can render without a running terminal, and Plan mode can restrict the current inventory before JavaScript support exists. When two capabilities can arrive in either order, the later delivery runs the combined check described under Requirement verification. This preserves a single owner for each connection without forcing unrelated work into sequence.

## What the investigation established

### Product and release boundaries

The [public Rust repository](https://github.com/xai-org/grok-build) covers the terminal application. The [VS Code migration guide](https://docs.grok.com/build/agents-window/help/getting-started/migrate-vscode) covers the desktop installation, which includes a VS Code-compatible editor with Open VSX extensions and a switchable Agents Window for concurrent agents, workspaces, diffs, worktrees, PRs and local/cloud handoffs. Cloud Agents work remotely. The separately installed `grok` command runs a terminal UI (TUI), headless `-p` requests and an Agent Client Protocol (ACP) server. The agent SDK documentation identified `@cursor/sdk` as an entry point for running the agent loop in evaluations. Desktop, SDK and CLI labels alone do not establish which functions a model receives.

| Evidence from December 19 | Identity | What it establishes |
| --- | --- | --- |
| Public Rust checkout at `../grok-build` from the Crystal Lattice root | `main` commit `2bdd1d6a6369de0e8c68132ea4539e9abd9e14a8` dated September 29, 2026. `SOURCE_REV` is `559751fdcec02d413e4c57c8832ab275e4f44980`. The `xai-grok-pager-bin` package declares `1.0.45`. | Periodic monorepo export covering the CLI, tools and agent runtime. It does not contain the full newer unified implementation or editor. |
| Signed macOS arm64 release `1.0.45` | `c33bff361a6f`, original Rust agent | 26 tools in both sampled protocols. The matching package version does not prove a byte-identical build from the exported revision. |
| Signed macOS arm64 unified stable release `2.0.25` | `d45bc0d81417`, public `1.0.116`, `agent-host` | 22 tools on Responses, 21 on Chat Completions, distinct prompt and behavior. The stable feed returned this version on the investigation date. |

**Evidence boundary.** Both clients ran with a synthetic project, temporary home, dummy key and a loopback model server. The server recorded decoded outgoing requests and scripted streaming text and tool calls. Real clients selected schemas, assembled context, checked permissions, ran local tools and launched child agents. The loopback server used `grok-4.7` as a custom model ID. Other Chat probes used `fixture`. There was no login, paid inference, real PR, cloud action or desktop request capture. Model quality, hosted settings, server-side prompts, true reasoning behavior, account-specific tools and desktop internals remain unknown. Recheck the version before applying these results to another release.

### Crystal Lattice starting point

`plugins/grok-tools/NOTICE` credits the MIT-licensed `@vibe-kit/grok-cli`. Its TypeScript lineage also appears in `application/python/agent_terminal_app/default_config/system_messages/reference/default-system-instructions/grok/agent-notes.md`. Its four tools are `view_file`, `create_file`, `str_replace_editor` and `bash`. Creation is exclusive, the edit fields are `old_str` and `new_str`, and the shell uses a small schema. In `application/python/agent_terminal_app/default_config/config.json` the `grok` profile selects OpenRouter `x-ai/grok-4.1-fast`, `grok_system_message`, `crystal_lattice_access`, the Grok package and Qwen tools with selected file tools disabled. Renaming these tools would leave different behavior, prompts and history.

Useful patterns live in `plugins/claude-tools` for captured instructions and model variants, `plugins/codex-tools` for command lifecycle, `plugins/tool-compat-shared` for filesystem helpers and `plugins/tool-schema-control` for inspecting prepared schemas. Check the actual consumer before reusing a backend. Shell session IDs, standard input, blocking, formatting and approval semantics differ by client.

### Unified tools in model order

The following signatures reconstruct the trusted interactive Responses sample. `?` means absent from JSON Schema `required`. Preserve spelling, case, order, nested constraints, field descriptions and descriptions of related tools when comparing complete requests. Availability varies by release, protocol and mode.

```text
Shell(command, working_directory?, block_until_ms?, description?, notify_on_output?)
Glob(target_directory?, glob_pattern)
CreateGoal(objective)
UpdateGoal(status)
Grep(pattern, path?, glob?, output_mode?, -B?, -A?, -C?, -i?, type?, head_limit?, offset?, multiline?)
Await(task_id?, block_until_ms?, pattern?)
Read(path, offset?, limit?)
Delete(path)
StrReplace(path, old_string, new_string, replace_all?)
Write(path, contents)
EditNotebook(target_notebook, cell_idx, is_new_cell, cell_language, old_string, new_string)
TodoWrite(todos, merge)
WebSearch(search_term, explanation?)
SendFeedback(title, details, product_area?, type, task_category?, failure_mode?, draft_id?)
Execute(code, background?)
AskQuestion(title?, questions)
Task(description, prompt, model?, resume?, subagent_type?, file_attachments?, interrupt?, run_in_background?)
GetMcpTools(server?, toolName?, pattern?)
ListMcpResources(server?)
FetchMcpResource(server, uri, downloadPath?)
SwitchMode(target_mode_id, explanation?)
CallMcpTool(server, toolName, description?, arguments?)
```

The corresponding local Chat request with the same `grok-4.7` name omitted `WebSearch`. Scope this observation to the tested clients and endpoints. Plan mode had 22 Responses tools too, with a different membership and order. The captured Responses `WebSearch` was a function with a required `search_term`. Live search behavior remains unverified.

### First turn and subsequent requests

The unified trusted Git example has a 6,704-character system message and a 14,347-character initial user context. Its 22 function descriptions alone total 42,662 characters, excluding field documentation. `Shell` accounts for 11,898. These sizes identify this sample and illustrate the importance of instructions inside tools. Dynamic values change them.

1. **System.** Pair programming, obeying the `<user_query>`, interpreting attached context, concise communication, formatting paths and links, linking PRs and issues, and avoiding internal tool names in explanations. The system favors dedicated file operations, standard tool calls, reading before editing, fixing introduced lint errors, avoiding redundant comments, and `startLine:endLine:filepath` citations. It explains numbered code, terminal state files, todos for nontrivial work, completing todos before finishing, and proactive mode selection. Interactive runs add the user-guide path. The earlier primary template distinguishes an unattended autonomous run from interactive use more explicitly.
2. **User context.** The unified prefix has `<user_info>` with OS, shell, workspace, Git membership, local date and terminals directory, then `<git_status>` when applicable, `<agent_transcripts>`, `<rules>` and `<agent_skills>`. Git status is a startup snapshot. Terminal files expose working directory, recent commands, PID, exit code and output. The client exposes saved session transcripts by path and ID. Workspace rules and built-in user rules are separate. The latter include direct phrasing and browser verification of real interactions, affected views, regressions and responsive layouts. A standalone non-Git sample also contained worktree guidance.
3. **Task.** A separate user message contains `<user_query>\nRead hello.py and tell me what it does.\n</user_query>`. Unified Responses used arrays of `input_text` blocks for these user messages. The older client used strings, an additional user-role `<system-reminder>` announcing skills and the bundled research workflow, then the query. In the corresponding older Git run the system, prefix and reminder measured 9,034, 2,917 and 626 characters.
4. **Provider fields.** Responses sent `input`, ordered function definitions, `stream=true`, `store=false`, a per-session `prompt_cache_key`, a concise reasoning summary and `include=["reasoning.encrypted_content"]`. Unified used `tool_choice=auto`. The main sample omitted explicit effort. Preserve ordered native output items, including opaque reasoning items when supplied, across tool calls. Real reasoning items were absent from the mock. Chat used `messages` and nested function definitions. Compare the prepared outbound payload and next turn, since provider adapters can transform both.
5. **Auxiliary calls.** Unified requested a session title through `session_title`, a dashboard summary and a separate next-message prediction. Their order can vary. The earlier dashboard request reused the main tools and history with an appended reminder. Classify requests by purpose and final input, never just by position or tool count. Keep auxiliary output separate from the main conversation.

### Trust, rules and skills

With no folder trust the synthetic `AGENTS.md` content was absent. With trust the content appeared. Both clients included Markdown rules from `.grok/rules`, `.claude/rules` and `.cursor/rules`. Unified also included `.cursor/rules/other.mdc` containing `alwaysApply: true` frontmatter. The earlier sample omitted that rule. The original guide covers home rules and accumulation from Git root to working directory, filenames `Agents.md`, `Claude.md`, `CLAUDE.md`, `CLAUDE.local.md`, `AGENT.md`, `AGENTS.md` and case-insensitive deduplication. Recheck those details for unified before claiming exact precedence.

The fixture skill under `.grok/skills/fixture/SKILL.md` advertised its name, description and location without its body. Unified exposed 18 bundled skill descriptions in the clean trusted run, covering workflow creation/migration, long-running work, media, documents, session resumption across clients, skill authoring and other topics. A manual skill can be available while omitted from automatic selection. `/code-review` demonstrated full body injection. Use live paths and installed capabilities in any recreation. Historical paths and synthetic examples are data, never active instructions.

### Execution and results

| Area | Observed behavior or advertised contract |
| --- | --- |
| Read and search | `Read` recommends batching. Although the schema advertises a padded pipe separator, reading a one-line file actually produced `1→print("hello")` and a trailing newline. `Grep` supports `content`, `files_with_matches` and `count`, context flags, pagination, type and multiline matching. A single match produced `<workspace_result workspace_path="…">`, relative `hello.py`, `  1:print("hello")`, and a closing tag on separate lines. The older client used a count and absolute path. A missing file returned `Error: <absolute path> does not exist.` |
| Serialization | Both Responses clients sent the arrow-prefixed text directly in `function_call_output.output` with the matching call ID. After decoding the Chat request, unified `tool.content` was itself a JSON-encoded string, including quotes and escapes. Earlier Chat used plain text. Check the raw decoded field before applying another JSON conversion. |
| Editing | `Write(path, contents)` supports overwrite. `StrReplace` advertises exact unique matching or `replace_all`. A headless edit required permission. Once `--allow Edit --allow Write` was supplied to the fixture, both clients accepted a first-call replacement before a read. Read-first is a model instruction in this case. Repeating the now-missing match produced corrective advice to read again. Unified returned absolute paths on successful update and creation. Notebook operations have a distinct cell schema. |
| Shell | `pwd` returned `exit: 0` plus the directory and newline. Unified advertises a 30,000 ms foreground default including startup, automatic transition to background when still running, zero for immediate background, and terminal files for large output. For user-requested monitoring, `notify_on_output` requires a regex `pattern` and a short `reason`. Its optional `debounce_ms` has a 5,000 ms minimum. The earlier shell describes middle truncation above 40,000 characters with a log path. Reprobe long jobs before adopting these limits across versions. |
| Waiting | `Await` can wait for a background job or pattern, or wait a duration without a task ID. Its instructions favor independent work over polling and describe completion notifications for unawaited jobs. Check delivery timing and deduplication separately from schema fidelity. |
| JavaScript | `Execute` exposes a persistent sandbox with top-level await and host-mediated operations including `host.read`, `host.write`, `host.list`, `host.run`, `host.info` and MCP. Two real calls evaluated `const greeting = await host.read("hello.py"); greeting` then `greeting.length`, yielding 15 in the second cell. Its description says there is no ambient filesystem, network, environment or subprocess access, host calls are separately permissioned, shells start fresh, foreground cells stop after 300 s and background workflows can run longer. Only the two-cell example was exercised. |
| Coordination | `TodoWrite` requires `merge` and at least two items with `id`, `content`, `status` in `pending`, `in_progress`, `completed`, `cancelled`. Merge is by ID. `AskQuestion` uses `id`, `prompt`, `options` with at least two `{id, label}` choices for decisions requiring user input. `CreateGoal` calls for an explicit request. `UpdateGoal.status` enumerates `active` and `complete`. Pausing is user-controlled. |
| Delegation | `Task` names `generalPurpose`, `explore` and `best-of-n-runner`. The description asks for a type but the schema makes it optional. It encourages concurrent agents for broad exploration and direct tools for narrow searches. Unified Explore got a specialized user reminder and 16 Chat schemas. Compared with the parent it omitted `CreateGoal`, `UpdateGoal`, `SendFeedback`, `AskQuestion` and `Task`. Edit schemas remained visible. The parent received output and a resumable ID. Earlier general-purpose delegation used a different system prompt and 21 tools. These were different roles. Neither run established every child permission or resume behavior. |
| Integrations | Model Context Protocol (MCP) tool discovery, invocation and resource listing/fetch are distinct. Mind `toolName` and `downloadPath` casing. `SendFeedback` advertises drafting locally, with types `bug`, `idea`, `missing_capability`. No submission was tested. |

### Workflow findings

- **Commits.** The unified `Shell` description carries the workflow. It requires explicit user intent, parallel inspection of status, staged and unstaged diffs and recent history, a message consistent with the project, attention to secrets and hooks, and restrictions on amending or pushing. It discourages changing Git config or bypassing hooks. No dedicated commit function was present.
- **Opening PRs.** The same tool instructs the agent to inspect upstream tracking, status, diffs, log and `git diff <base>...HEAD`, cover all commits in the branch, then create a branch or push with upstream tracking if needed. The instructions specify `gh pr create` with a heredoc containing a summary and test plan, followed by the PR URL in the reply. It specifically excludes `TodoWrite` and `Task` in this workflow. The earlier prompt uses scratch files with `--body-file` and `git commit -F` for multiline text. The captures establish the instructions only. No PR was published.
- **Interactive review.** Unified `/code-review` attached an entire `<manually_attached_skills>` block as a second content item alongside the user query. The skill disables automatic model invocation. It asks for a strict maintainability review of branch changes, simpler abstractions, less branching and duplication, strong boundaries and actionable structural feedback. It flags files crossing roughly 1,000 lines. The earlier client sent an ordinary query. In headless Chat, `/review`, `/pr`, `/create-pr` and `/commit` were literal user text in both clients. In the unified TUI, typing `/review` and pressing Enter selected the fuzzy `/auto-review` permission classifier toggle. `/pr` selected `/preferences` in both TUIs. Inspect the selected command as well as the typed input.
- **Plan.** Typing `/plan Update the greeting.` into the running TUI removed `/plan` from the task. Unified changed the system message and added a `<system_reminder>` to the user turn restricting edits, requesting focused clarification and requiring a plan for approval. `Execute` disappeared and `CreatePlan(name?, overview?, plan, todos?)` appeared after `AskQuestion`. `SwitchMode` describes `plan` and `agent`. Earlier kept the 26 tools and added a separate `<system-reminder>` with plan-file guidance. Passing the same text through `-p` left the prefix literal in these tests. A startup positional slash argument did not yield a usable planning capture. Drive the running composer to test interactive dispatch.
- **Long work.** Original source covers `/loop`, schedules, monitors, goals, independent verification, optional todo reminders, hook context, diagnostics and Rhai workflows including `deep_research.rhai`. The newer client describes JavaScript modules, `/create-workflow`, `/workflow`, Rhai migration and importing `deep-research` from `Execute`. The earlier compaction policy defaults to 85% context usage and a 300 s generation budget, with optional memory flush and two-pass summarization. Unified thresholds, goal verification, interruption and recovery need direct investigation.
- **Desktop and cloud.** Documentation described `/review` selection, `/review-bugbot` for bugs and regressions, `/review-security`, `/agent-review` for local work, `/split-to-prs`, `/autopilot` for PR feedback, conflicts and checks, and `/automate` for event-driven cloud workflows. Bugbot also has a hosted PR review path. Do not infer CLI implementations from these names.

### Two different kinds of completion

**Desktop Tab** is documented as a specialized built-in next-edit model considering surrounding code, recent edits, diagnostics and related files. It supports multiline changes, imports, partial acceptance and movement across files. The Rust checkout does not establish its weights, serving protocol, exact request or training recipe.

**Terminal next-prompt suggestions** are a separate tool-free prediction call after an assistant reply. The UI shows ghost text accepted with Tab. The prompt asks for the user's most likely next line in their own style, typically 2–12 words or `NONE` when uncertain, including after errors or misunderstandings. It discourages filler, questions, repeats and new ideas. Both clients included the working directory. Unified sent the human task and assistant reply in the sample. Earlier also sent part of the contextual prefix. Earlier code walks backward over human and assistant text, excludes tools and synthetic user turns, budgets about 24,000 bytes overall and 1,500 for most messages, gives the newest assistant more room, then restores order. It keeps a sanitized first line and suppresses silence tokens. The model may be pinned or selected from client hints, session and catalog, including the `grok-4-1-fast-non-reasoning` alias. Earlier sent temperature 0.2 and a 64-token cap. Unified omitted both. The earlier setting is `[ui].prompt_suggestions`, with policy and remote overrides. Fuzzy commands, paths and shell completion are separate features. Suggestion generation has its own cost and privacy implications.

## Reference captures and reproduction

### Local capture index

`artifacts/grok-build-2026-12-19/` is a Git-ignored local reference set containing `README.md`, `capture.py`, 34 validated JSON files and extracted text. File names below are relative to its `1.0.45/` and `2.0.25/` directories. The binaries are separate downloads. Use the reproduction procedure when the captures are unavailable. Keep normal tests independent of the local captures and sibling checkout.

| Files within a version | Use |
| --- | --- |
| `interactive.json`, `tools.json`, `signatures.md`, `system.txt`, `context.txt`, `shell.txt` | Start with the full trusted Git Responses request, then inspect extracted fields. |
| `headless.json`, `headless-read.json`, `interactive-chat.json`, `named-chat.json`, `untrusted-chat.json` | Entry point, serialization, model name and trust comparisons. `headless.json` predates the additional rule directories. `named-chat.json` and `headless-read.json` use the same local `grok-4.7` ID on non-Git fixtures. |
| `tool-results-chat.json`, `edit-results-chat.json`, `delegation-chat.json`, `child-chat.json`, unified `execute-chat.json` | Actual calls, follow-up result messages and delegation. |
| `plan.json`, `code-review.json`, `slash-headless-chat.json`, unified `review-skill.txt` | Compare TUI interception with literal queries and skill attachment. |
| `suggestion.json`, `dashboard.json`, unified `title.json` | Ancillary requests. |

### Reproduce the client requests

If necessary, fetch the pinned Git commit from `https://github.com/xai-org/grok-build.git` into an unused sibling directory. The original signed arm64 objects were `https://x.ai/cli/grok-1.0.45-macos-aarch64` and `https://x.ai/cli/unified/agent-host-2.0.25-macos-aarch64`. Availability can change. Record a different revision separately if necessary. Both were signed by X.AI Corporation, macOS team `5Y6N3AJ54S`. SHA-256 values were `7c850a97f900fee60b4cbe6b4aa2d873a0ceec9d11430e3a7917728e8c6091e1` and `56a61d1d2a0636ef581fa187f9e1eaf13d707576035c8bfb06453c6737428ad6` respectively. The unified `.sha256` matched. The stable pointer was `https://x.ai/cli/unified/latest`.

On macOS, run `capture.py` from the Crystal Lattice root with a verified binary and new output directories if the local reference set is present. It uses Python 3, Git, `codesign`, `sandbox-exec` and a pseudo-terminal. It was checked against both releases in both modes. It captures the baseline and auxiliary requests only.

```sh
python3 artifacts/grok-build-2026-12-19/capture.py /path/to/grok /tmp/new-grok-tui
python3 artifacts/grok-build-2026-12-19/capture.py /path/to/grok /tmp/new-grok-headless --headless
```

To reproduce the baseline without the script or exercise additional tool and command scenarios, use the following procedure.

1. Use a disposable home and project with no credentials, personal files or configured services. Set `HOME` and `GROK_HOME` there, disable updates, isolate outbound traffic to loopback and use only dummy credentials. Trust only the synthetic project. Create an empty Git repository on `main` with `hello.py` containing `print("hello")` and a newline, `copied.py` containing `print("test")` and a newline, and `AGENTS.md` containing `Use fixture conventions.` Add distinct single-line samples to each vendor's `rules/example.md`, the always-applied Cursor rule and an identifiable skill with separate description and body. For isolated runtime tests use a fresh non-Git directory with just `hello.py` and `AGENTS.md`.
2. In `$GROK_HOME/config.toml` define `[model."grok-4.7"]` with `model = "grok-4.7"`, `name = "Fixture"`, `base_url = "http://127.0.0.1:<port>/v1"`, `api_key = "dummy-local-key"`, `api_backend = "responses"`, `context_window = 200000`. Also probe `chat_completions`. Serve `/v1/models` with the matching ID. Record POST bodies at `/v1/responses` or `/v1/chat/completions`, decompressing if needed. Exclude credentials and transport headers.
3. Run `grok -m grok-4.7 --trust "Read hello.py and tell me what it does."` in a pseudo-terminal or use `-p` before the query for headless. For slash tests start with no initial query and type into the running TUI. Return a streamed `Done.` answer. For Responses, emit created, output-item added, text delta, output-item done and completed events including `created_at` and usage with input/output token details. The earlier client rejected missing fields. For Chat, send assistant delta chunks, a finish reason and `[DONE]`. Wait for auxiliary requests and exit the TUI with `/quit`.
4. Exercise actual tools by streaming a function call with a unique ID and JSON arguments on the main request. Supply one call per round, inspect the next request for the matching result, then finish. For Chat use `tool_calls`. For Responses emit `function_call` items with argument deltas and completion. Never issue calls from the title, dashboard or suggestion requests. Probe reading `hello.py`, grepping `hello` in that file, reading `absent.py`, and `pwd`. Separately try replacing `hello` with `hi`, reading back, repeating the replacement, reading again and writing `copied.py`. For the controlled edit run allow only the relevant fixture actions. Delegation used `--allow Task --allow spawn_subagent` with a foreground child asked to inspect `hello.py` once. The JavaScript example above needs two successive calls. Use a new untrusted workspace for the trust control.
5. Keep the release, model ID, API, mode, role, trust and fixture content alongside comparison data. Normalize variable paths, session IDs, cache keys, dates and timing only. Preserve field omission, tool order, role boundaries, quoting and whitespace in model-visible results. Do not silently substitute documentation for a missing observation.

### Public Rust source map

All paths below start at `../grok-build/crates/codegen/` relative to the platform root. Line numbers refer to the pinned commit. The original release derives JSON schemas from typed Rust inputs using `schemars::JsonSchema`. Descriptions, advertised schemas, execution, result rendering and tests are available. The full unified wrappers and their tests were not located in this export.

| Question | Reference |
| --- | --- |
| How does a tool become visible? | `xai-grok-agent/src/config.rs` lines 120–139 and 242–295 define aliases and tool sets. `run_terminal_cmd` becomes `run_terminal_command`, `task` becomes `spawn_subagent`, and `run_in_background` becomes `background`. `xai-grok-agent/src/builder.rs` around 750 injects and filters tools. Check `xai-grok-tools/src/registry/types.rs`, `xai-grok-workspace/src/session/tool_config.rs` and `xai-grok-shell/src/tools/config.rs` for finalization and remote settings. Standard, concise, hashline and Codex variants differ. |
| Where are schemas and semantics? | Under `xai-grok-tools/src/implementations/grok_build/`, `read_file/mod.rs` lines 119, 131, 396 and 778 cover description, input, behavior and execution. Also inspect `read_file/observation.rs` and tests. `search_replace/mod.rs` lines 56, 69 and 138 and `helpers.rs` cover replacement. `bash/mod.rs` lines 221, 1365, 1635, 1725 and tests around 4525 cover input, exported schema, advertised schema and execution. `grep/mod.rs` includes schema tests. Inspect `implementations/opencode/` for the older write implementation. |
| How are instructions assembled? | `xai-grok-agent/templates/{prompt,subagent_prompt,apply_patch_prompt}.md`, `xai-grok-agent/src/prompt/{context,user_message,agents_md,skills}.rs`, `xai-grok-shell/src/session/acp_session_impl/prompt_build.rs`. Template branches cover interactivity, tools, memory, browser checks and reminders. |
| Where are later-turn changes? | `xai-grok-tools/src/reminders/`, `xai-grok-agent/src/{system_reminder,compaction}.rs`, `xai-grok-shell/src/session/acp_session_impl/tool_calls.rs`, `xai-grok-shell/src/session/templates/goal_*` and `xai-grok-shell/src/session/workflows/deep_research.rhai`. |
| Where are suggestions implemented? | `xai-grok-shell/src/session/helpers/prompt_suggest.rs`, `xai-grok-shell/src/session/acp_session_impl/recap.rs`, `xai-grok-shell/src/util/config/resolve/prompt_suggest.rs`, `xai-grok-pager/src/views/prompt_suggestion.rs` and `xai-grok-pager-pty-harness/tests/pty_e2e/prompt_suggestion_ghost_tab_accepts.rs`. |

For comparison the older 26 names, in order, were `run_terminal_command`, `read_file`, `search_replace`, `list_dir`, `grep`, `kill_command_or_subagent`, `todo_write`, `get_command_or_subagent_output`, `spawn_subagent`, `scheduler_create`, `scheduler_delete`, `scheduler_list`, `monitor`, `search_tool`, `use_tool`, `workflow`, `enter_plan_mode`, `exit_plan_mode`, `ask_user_question`, `send_feedback`, `web_search`, `image_gen`, `image_edit`, `image_to_video`, `reference_to_video`, `write`. The old read uses `target_file`, `offset`, `limit`, `pages`, `format`. The editor uses `file_path`, `old_string`, `new_string`, optional `replace_all` and advertises creation with an empty old string. Write uses `file_path` and `content`. The command requires `description`. `wait_commands_or_subagents` existed in code and the older child sample but was absent from the parent capture.

The Rust tree has Apache 2.0 licensing and separate third-party notices, including Codex and OpenCode ports. Check `LICENSE`, `THIRD-PARTY-NOTICES` and `xai-grok-tools/THIRD_PARTY_NOTICES.md` before adapting source. The public license does not by itself establish permission to redistribute prompt text or other content from the newer executable. Keep captured material local for comparison until provenance and reuse terms are established.

## Execution plan
Status: Draft

### Proposed implementation and delivery priorities

Use the selected release's actual requests and results as the compatibility reference. Use the public Rust source to understand algorithms and identify test cases. Resolve disagreements through controlled probes against the selected binary. A useful first milestone is a real Crystal Lattice coding turn with the correct instructions and tools that reads, changes and verifies a small project, including recovery from a failed operation.

| Suggested milestone | Capabilities |
| --- | --- |
| 1. Coding turns | Select the profile and prepare provider requests. Add file inspection, editing, command execution, waiting and the full session context. Git and PR guidance travel with the shell tool. |
| 2. Interactive development | Discover and invoke skills, review changes, update todos, ask questions, present plans and delegate to child agents. |
| 3. External integrations and continuity | Add web search, MCP and long-session handling. |
| 4. Automation and feedback | Provide persistent JavaScript, reusable workflows, goals and local feedback drafts. |
| 5. Terminal and session assistance | Offer next-prompt suggestions, titles and dashboard summaries. Each can use existing sessions and provider configuration from the outset. |

**Proposed responsibilities.** Use a tool plugin for schema registration, execution, precise observation formatting and capability-dependent descriptions. Reuse shared helpers where result, lifecycle and path semantics match. Keep session-specific state outside short-lived plugin instances. Use the existing application configuration and instruction mechanism for profile selection, and request preparation hooks for dynamic context. Avoid re-inserting the initial prefix on every turn or persisting transient runtime reminders as human input. The mode state, rendered instructions and actual executable inventory need to change together. Keep host authorization independent of the model's instructions.

Trace the real path from `application/python/agent_terminal_app/default_config/config.json` through `core/python/agent_app/application_future.py`, `core/python/agent_app/tool_loop.py`, `core/python/agent_core/core.py` and the selected provider. Check `plugins/docs/index.md`, `plugins/docs/tool-plugins.md`, `plugins/docs/feature-plugins.md`, `plugins/docs/managed-background-processes.md` and each owning package's local guidance before changing behavior. Use provider-specific serialization at the provider boundary. Preserve native call IDs and history there. Check whether an existing adapter can emit the chosen xAI protocol before adding a new provider or changing shared interfaces.

### Implementation decisions and open questions

The release and integration choices below remain open. The proposed milestones group features by value to users. Only explicit dependencies constrain scheduling.

| Decision | Recommendation and tradeoff |
| --- | --- |
| Release and protocol | Target unified `2.0.25` on Responses first and keep `1.0.45` as a source reference. This matches the newest observed release and leaves more behavior to verify empirically. Consider Chat as a separate compatibility target because of tool selection and encoding. Decide the real provider, model and any hosted verification budget. |
| Package and compatibility | Add `plugins/grok-build-tools` and a separately selectable profile, preserving the existing `grok` configuration. This avoids disrupting earlier users but adds a profile to maintain. Decide which platform additions can appear in the model context. |
| Fidelity limits | Preserve observed protocol details for enabled capabilities. Advertise only working tools, skills, paths and services and document unavoidable differences. Decide how to handle restrictions on reuse of captured text and where any approved sanitized fixtures belong. |
| Security and state | Decide trust sources, confirmation policy, job ownership, user-visible approval flow, persistence of goals, transcripts and child access, MCP permissions and JavaScript isolation before enabling those features. An advertised tool does not confer permission. A persistent execution environment requires a dedicated security design. |
| Product scope | Recommend starting with the terminal environment. Treat editor next-edit prediction, desktop-only commands, hosted review, cloud automation and an independently supported earlier profile as separate scope decisions. Decide when to enable suggestions, titles and summaries, including their separate inference costs and data access. |

### Documentation

Document the approved profile, supported tools, setup, examples and limitations in the owning plugin's README or package docs. Put profile selection, permission and terminal interaction guidance with the application. Record provenance, release-specific differences and repeatable capture procedures for maintainers with the owning package. Follow `docs/development/documentation.md` and `docs/development/crystal-lattice-documentation.md`. Publish only implemented, verified behavior.

### Task checklist

- [ ] Resolve the scope and compatibility decisions relevant to each delivery before its implementation.
- [ ] Deliver the selected capabilities with their own verification and documentation, observing the declared dependencies.
- [ ] Verify the integrated coding environment and record any remaining differences against the selected baseline.

### Requirement verification

**Combined coding turn (GB-1 and GB-2).** The parent owns this check once the coding capabilities are present. Select the profile through production configuration and open an application session against a loopback model endpoint. Compare the first request with the release baseline, normalizing dynamic values only. Stream tool calls to read a file, attempt a replacement with a missing match, correct it and run a command to verify the result. Inspect the actual file and each subsequent provider request for results, call IDs, ordering and context. The endpoint scripts only the model’s decisions. The application, provider adapter, plugin dispatch and host operations run normally.

Each named check below belongs to the capability in the first column. Use the selected production client and provider path. For a feature spanning the frontend and server, exercise the production frontend adapter and public backend together. Keep ordinary verification offline and record any remaining gaps in hosted behavior separately.

| Owner | Decisive check |
| --- | --- |
| Agent and plugin foundation | **Selected session request.** Start a session through the application with the chosen profile. Inspect its actual outgoing envelope, enabled tools and provider-specific history on continuation. Compare an existing profile as a compatibility control. |
| File reading and search | **Locate and read.** Locate a real fixture through glob and grep, then read the match and a missing path. Compare the next provider inputs, including line prefixes and escaping. |
| File modification | **Mutation round trip.** Change fixture files and a notebook through the agent. Compare stored contents and reported success and failure, including a denied change. |
| Shell and background execution | **Command completion.** Run a foreground command and a background process through the agent, await output and check terminal state and notification delivery. With workspace context enabled, resolve the advertised terminal reference to the real command output. |
| System instructions and context | **Workspace startup.** Compare trusted and untrusted Git and non-Git sessions across two turns for actual rules, roles, snapshot and prefix placement. |
| Skills and review | **Manual review.** Invoke the review skill in the running composer and inspect the submitted content alongside a normal turn with only discoverable metadata. |
| Planning and coordination | **Plan transition.** Enter Plan through the composer, exchange a question and answer, update todos and present a plan. Check the user decision, effective tools and next request. With JavaScript available, verify its removal in Plan mode. |
| Subagents | **Child round trip.** Launch a real child through the parent, inspect its provider request and verify foreground return, background completion and resumption through the parent session. |
| Web search | **Search result.** Exercise the selected adapter with a controlled search endpoint and inspect source information and errors returned to the model. |
| MCP | **Server discovery to result.** Discover and invoke a tool and fetch a resource through the configured MCP runtime and a local server. Inspect the following provider request. |
| Compaction and continuity | **Resume after compaction.** Trigger the supported compaction path in a real session, resume it and inspect the next request for retained context and valid history. |
| Persistent JavaScript | **Two-cell execution.** Read the fixture through the real host, reuse the binding in a second cell and verify permission enforcement and session separation. Exercise the supported host calls through the corresponding runtimes. |
| Goals and workflows | **Workflow completion.** Run a scheduled workflow that delegates work, continues across turns and evaluates completion using actual output. |
| Feedback | **Draft round trip.** Create and update a draft through the tool and inspect the same draft in the user-facing review surface without transmitting it. |
| Terminal prompt suggestions | **Composer prediction.** Complete a turn, inspect the auxiliary request, accept a suggestion with Tab and exercise silence and superseded responses. Check the next submitted message. |
| Auxiliary inference | **Session metadata.** Trigger title and summary generation on a configured session, inspect both requests and displayed results, then verify the main history is unaffected. |
