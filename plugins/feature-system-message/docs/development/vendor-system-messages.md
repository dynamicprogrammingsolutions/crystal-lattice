# Where the vendor system messages come from

The application's default system messages for Gemini, Qwen, Grok and Kimi
live in `application/python/agent_terminal_app/system_messages/<vendor>/`
(`template.md` with placeholders and the section files) and are composed by
this plugin from the application's default configuration. They were derived
in March 2026 from the four command-line tools' own prompts.

This page keeps what is needed to derive them again when a vendor changes
its prompt: the upstream sources, what the upstream does, the placeholders
and their rules. The vendors' text itself is not kept here — it is theirs,
and their repositories are named below. The reconstruction kits the
templates were derived from (raw sections, compiled examples, notes) were
removed from the application's default configuration on 2026-12-30; they
had been shipped in the tool's archive in three copies and held its deepest
paths. The completion notes of the release-by-commit task
(`tasks/20261224-release-builds-by-commit.md`) say what was removed and
from which commit it can be restored.

The kits recorded no upstream commit. The repositories and paths below are
as the kits read them in March 2026; check them against the current source
before relying on them.

## Gemini — https://github.com/google-gemini/gemini-cli

Sources:

- `packages/core/src/core/prompts.ts`
- `packages/core/src/prompts/promptProvider.ts`
- `packages/core/src/prompts/snippets.ts`
- `packages/core/src/prompts/snippets.legacy.ts`
- `packages/core/src/core/__snapshots__/prompts.test.ts.snap`

Anchors: `renderPreamble`, `renderCoreMandates`, `renderPrimaryWorkflows`,
`renderPlanningWorkflow`, `renderOperationalGuidelines`, `renderSandbox`,
`renderGitRepo`, `renderUserMemory`.

What upstream does: builds the prompt compositionally rather than from one
blob; switches between modern and legacy snippet sets; selects the primary
or the plan-mode workflow by approval mode; injects the subagent, skill,
hook-context, sandbox, git and local-context sections conditionally; appends
contextual instruction content after the main body (`renderFinalShell`).

Fidelity gaps on this platform: `GEMINI.md` discovery and its hierarchical
precedence are host behaviors, not prompt text; plan mode needs real tool
and policy support; skill and hook-context sections should be rendered only
when the host supports them; upstream tool names must be reconciled with
the tools actually enabled.

Placeholders:

| placeholder | rule |
| --- | --- |
| `{{PREAMBLE}}`, `{{CORE_MANDATES}}`, `{{OPERATIONAL_GUIDELINES}}` | the upstream's static sections |
| `{{INTERACTION_MODE}}` | `interactive` for ordinary execution, `autonomous` when the agent continues without more input |
| `{{CONTEXT_FILENAMES}}` | the local instruction files that are authoritative (`GEMINI.md`, possibly a list) |
| `{{AVAILABLE_SUBAGENTS_SECTION}}`, `{{AVAILABLE_SKILLS_SECTION}}` | omitted unless the host has subagents or activatable skills; otherwise the section with the list filled in |
| `{{HOOK_CONTEXT_SECTION}}` | omitted unless the host provides `<hook_context>` input |
| `{{WORKFLOW_SECTION}}` | the standard development workflow, or a host-specific read-only planning section; no Gemini-specific plan-mode language where the host lacks those controls |
| `{{YOLO_SECTION}}` | omitted unless the host has a reduced-interruption mode; wording kept truthful |
| `{{SANDBOX_SECTION}}` | omitted when sandbox state is unknown or irrelevant; otherwise the kind and the explanation (`{{SANDBOX_KIND}}`, `{{SANDBOX_EXPLANATION}}`) |
| `{{GIT_SECTION}}` | omitted outside a git repository |
| `{{CONTEXT_FILES_SECTION}}` | omitted when no local instruction or memory files are loaded; otherwise the header and the loaded context |

## Qwen — https://github.com/QwenLM/qwen-code

Sources:

- `packages/core/src/core/prompts.ts`
- `packages/core/src/core/prompts.test.ts`

Anchors: `getCoreSystemPrompt`, `getToolCallExamples`,
`generalToolCallExamples`, `qwenCoderToolCallExamples`,
`qwenVlToolCallExamples`, `getPlanModeSystemReminder`.

What upstream does: builds most of the default prompt as one base string;
appends sandbox guidance, git guidance, model-sensitive tool-call examples
and user-memory text; allows an environment-variable override and write-back
of `system.md`; switches the example style by model-name heuristics or
explicit environment variables.

Fidelity gaps on this platform: textual tool-call examples are not
appropriate when the provider exposes native structured tool calls;
absolute-path instructions depend on the configured tool surface; the
new-application section may conflict with the project's own design systems
and frontend conventions.

Placeholders:

| placeholder | rule |
| --- | --- |
| `{{INTRODUCTION_AND_CORE_MANDATES}}`, `{{PRIMARY_WORKFLOWS}}`, `{{OPERATIONAL_GUIDELINES}}` | the upstream's static sections |
| `{{TASK_MANAGEMENT}}` | the upstream's section; "todo-writing tool" rewritten to the planning mechanism the host has |
| `{{SANDBOX_SECTION}}` | omitted when sandbox state is unknown; otherwise heading and body (`{{SANDBOX_HEADING}}`, `{{SANDBOX_BODY}}`) |
| `{{GIT_SECTION}}` | omitted outside a git repository |
| `{{MODEL_TOOL_CALL_EXAMPLES}}` | one style by provider (`{{TOOL_CALL_EXAMPLE_STYLE}}`: general bracketed, qwen-coder XML); omitted where the provider exposes native structured tool calls — usually the case here |
| `{{USER_MEMORY_SUFFIX}}` | omitted when nothing is appended; otherwise the memory or local-instruction text (`{{USER_MEMORY_TEXT}}`) |

Absolute paths: the upstream prompt assumes absolute-path file tools. Keep
`Always use absolute paths when referring to files with tools.` where that
holds; otherwise rewrite it, for example to `Resolve user-provided relative
paths against the workspace root before reading or writing files.`

## Grok — https://github.com/superagent-ai/grok-cli

The community Grok CLI (an open-source coding agent for the Grok API; not
xAI's own tool).

Sources:

- `src/agent/grok-agent.ts`
- `src/grok/tools.ts`

Anchors: the custom-instruction injection near the constructor setup; the
tool inventory block of the default system message string; the current
working directory interpolation; `GROK_TOOLS` and the schema definitions in
`src/grok/tools.ts`.

What upstream does: constructs one compact system message in the agent
constructor; injects a custom-instructions block before the default guidance
when there are custom instructions; hardcodes the visible tool list and
mentions `edit_file` only when Morph support is configured; appends the
current working directory from `process.cwd()`.

Fidelity gaps on this platform: the real-time web and X claim must not be
copied unless the host has the capability; confirmation wording is
host-specific; the tool inventory must be generated from the configured
tool surface.

Placeholders:

| placeholder | rule |
| --- | --- |
| `{{INTRODUCTION}}`, `{{TOOL_USAGE_RULES}}`, `{{WORKFLOW_AND_RESPONSE_GUIDANCE}}` | the upstream's static sections |
| `{{CUSTOM_INSTRUCTIONS_SECTION}}` | omitted when there are no custom instructions; otherwise the inserted block, followed by a line saying the standard instructions still apply |
| `{{AVAILABLE_TOOLS_SECTION}}` | the section with `{{TOOL_LIST}}` set to the actual visible tools; no tool the host does not expose |
| `{{WEB_AND_REALTIME_CAPABILITIES_SECTION}}` | omitted by default; included only where current web or social-data access really exists |
| `{{WORKING_DIRECTORY_LINE}}` | the line with `{{WORKING_DIRECTORY}}` set to the current directory |

Confirmation wording: upstream assumes a specific confirmation flow. Keep
its spirit, rewrite it where the host differs — for example `File operations
and bash commands will automatically request user confirmation before
execution.` becomes `Modifying file operations and shell commands may
require user confirmation depending on host policy.`

## Kimi — https://github.com/MoonshotAI/kimi-cli

The Python implementation the kits read (the `kimi_cli` package).

Sources:

- `src/kimi_cli/agents/default/system.md`
- `src/kimi_cli/agents/default/agent.yaml`
- `src/kimi_cli/soul/agent.py`
- `src/kimi_cli/soul/kimisoul.py`
- `src/kimi_cli/soul/dynamic_injections/plan_mode.py`
- `src/kimi_cli/skill/__init__.py`

Anchors: `BuiltinSystemPromptArgs` and `_load_system_prompt(...)` in
`soul/agent.py`; the plan-mode injection builders in
`soul/dynamic_injections/plan_mode.py`; skill discovery and formatting in
`skill/__init__.py`.

What upstream does: loads a Jinja2 template from `agents/default/system.md`
with `StrictUndefined`; supplies built-in variables for the current datetime,
the working directory and its listing, the root `AGENTS.md`, discovered
skills and additional workspace directories; appends dynamic injections
after the base prompt (plan-mode reminders most notably); treats skills as a
layered discovery over built-in, user and project directories.

Fidelity gaps on this platform: no model of Kimi's dynamic plan-mode
reminders; no skills system to fill `KIMI_SKILLS`; no rendering of
additional workspace directories; Kimi's approval, rejection, checkpoint and
revert flows are host-specific and are not copied.

Placeholders:

| placeholder | rule |
| --- | --- |
| `{{INTRODUCTION}}` | the upstream's section; `{{ROLE_ADDITIONAL}}` is a short role override from `agent.yaml`, omitted when none is configured |
| `{{PROMPT_AND_TOOL_USE}}` | the upstream's section; the parallel-tool-call guidance kept; the `<system-reminder>` paragraph rewritten or omitted where the host injects no such tags |
| `{{GENERAL_GUIDELINES_FOR_CODING}}` | the minimal-change and git-mutation guidance as it is, unless the host has stronger policies |
| `{{GENERAL_GUIDELINES_FOR_RESEARCH_AND_DATA_PROCESSING}}` | the isolated-environment guidance kept where installing packages is possible |
| `{{WORKING_ENVIRONMENT_SECTION}}` | `${KIMI_NOW}` the current ISO datetime, `${KIMI_WORK_DIR}` the workspace root, `${KIMI_WORK_DIR_LS}` a listing taken at render time, `${KIMI_ADDITIONAL_DIRS_BLOCK}` the additional-directories block or empty; the operating-system subsection rewritten where sandbox status is unknown or paths are restricted |
| `{{PROJECT_INFORMATION_SECTION}}` | `${KIMI_WORK_DIR}` the workspace root, `${KIMI_AGENTS_MD}` the root `AGENTS.md` or empty; rewritten where the host already injects `AGENTS.md` |
| `{{SKILLS_SECTION}}` | `${KIMI_SKILLS}` the formatted inventory; the whole section omitted where the host has no skills |
| `{{ULTIMATE_REMINDERS}}` | the closing block, kept together |

What to copy nearly verbatim: the identity and mission statement, the
parallel tool-call emphasis, the same-language-as-user rule, the
minimal-change guidance, the git mutation caution, the isolated-environment
guidance for third-party installs, the ultimate reminders. What to keep with
placeholders: the current datetime, the working directory path and listing,
the root `AGENTS.md` contents, the optional role override. What to omit or
rewrite on this platform: the non-sandboxed operating-system claim when the
host is sandboxed or path-limited, the `<system-reminder>` authority model
when the host injects no such tags, the additional workspace directories
block without multi-root support, and any wording that assumes Kimi's tool
approval, rejection or session experience. Candidates for future features:
the skills section and skill discovery, plan-mode dynamic injections, the
ask-user structured question flow, subagent delegation, the checkpoint and
revert workflow.
