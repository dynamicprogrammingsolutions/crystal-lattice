# Claude Code 2.1.154 to 2.1.346 inspection

On December 11, 2026, the installed native Claude Code binary was updated with
`claude update` from **2.1.154** to **2.1.346**. The official latest release
resolved to [v2.1.346](https://github.com/anthropics/claude-code/releases/tag/v2.1.346)
at inspection time.

The investigation retains 19 matching cases per version: ten standard-tool
model/alias cases, plus no-tool, default-tool, and eager-tool cases for the
three Claude 5.5 models. All 38 CLI runs completed against the local fake
Messages endpoint with the expected fixed response.

## Reproduction and evidence

The [documented proxy/Ollama method](../README.md#forwarding-harness-setup)
was reproduced before the update. The historical default
`qwen3-coder-next:cloud` returned HTTP 410 because it was retired; the available
`glm-5.3-flash:cloud` alternative returned HTTP 402 for missing credits.
The installed local `qwen3.5:0.8b` completed the proxy round trip and exposed
the main system blocks and all eight selected tool schemas. The forwarding
capture was repeated successfully after the update too; the newer request
also includes the deferred-loading placeholder.

The legacy selector could incorrectly choose an auxiliary title-generation
prompt because that prompt also exceeds 1,000 characters. The selector now
chooses the largest system payload. The forwarding script also accepts
`--output-dir` so exploratory runs need not overwrite implementation fixtures,
and isolates its Claude config directory to keep personal memory out.

The [fake-endpoint workflow](../README.md#local-fake-endpoint-capture) records
the CLI's own compiled requests without depending on model output or account
access. It uses print mode, the same SDK/CLI entrypoint as the older documented
investigation. It does not extract code or infer prompts by asking a model to
describe them.

Artifacts:

- [2.1.154 captures](../fixtures/cli-requests/2.1.154/)
- [2.1.346 captures](../fixtures/cli-requests/2.1.346/)
- [Comparison summary](../fixtures/cli-requests/comparison-2.1.154-to-2.1.346/summary.json)
- [Opus system diff](../fixtures/cli-requests/comparison-2.1.154-to-2.1.346/standard-claude-opus-5-5.system.diff)
- [Sonnet system diff](../fixtures/cli-requests/comparison-2.1.154-to-2.1.346/standard-claude-sonnet-5-5.system.diff)
- [Opus tool diff](../fixtures/cli-requests/comparison-2.1.154-to-2.1.346/standard-claude-opus-5-5.tools.diff)
- [Opus context diff](../fixtures/cli-requests/comparison-2.1.154-to-2.1.346/standard-claude-opus-5-5.context.diff)

Raw forwarding logs remain ignored under `investigation/raw/cli-refresh/`.
No personal authentication material was used for the fake-endpoint matrix.

## Model-specific instructions

Claude Code does choose different prompts for different model IDs.
Using the same eight-tool profile:

| Model | 2.1.154 main behavioral block | 2.1.346 main behavioral block |
|---|---:|---:|
| Opus 5.5 | 5,072 characters | 6,853 characters |
| Sonnet 5.5 | 25,108 characters | 6,586 characters |
| Haiku 5.5 | 25,107 characters | 9,429 characters |

These are normalized captured block lengths, not token counts. The billing
block and the separate SDK identity block are excluded.

The older Sonnet/Haiku prompts contain the long `System`, `Doing tasks`,
`Executing actions with care`, `Using your tools`, `Tone and style`, and
multi-section memory instructions. The new 5.5 prompts use a compact
`Harness`, `Memory`, `Environment`, and `Context management` structure.
Opus already used a compact structure in 2.1.154.

The current three 5.5 prompts still differ. The Opus capture, for example,
includes a game-recreation restriction that the corresponding Sonnet capture
does not. Haiku has additional detailed instructions. The 2.1.346
Sonnet 4.6 and Haiku 4.5 top-level system text is identical under the controlled
standard-tool profile, while their model identity differs in the context
message.

Both CLI versions also vary tool descriptions by model. In 2.1.154, all eight
standard-tool definitions differ between Opus and Sonnet. In 2.1.346, only
`Bash` differs between those two captures: the Sonnet description contains
stronger dedicated-tool guidance. Thus a single universal tool-description
snapshot also loses observed behavior.

Alias resolution changed:

| Alias | 2.1.154 request model | 2.1.346 request model |
|---|---|---|
| `opus` | `claude-opus-4-8` | `claude-opus-5-5` |
| `sonnet` | `claude-sonnet-4-6` | `claude-sonnet-5-5` |
| `haiku` | `claude-haiku-4-5-20251001` | `claude-haiku-5-5` |

Full IDs should be used when comparing prompt variants across versions.
An alias alone changes both the CLI and the selected model.

## System text is no longer all in the top-level system field

The new requests retain top-level behavioral and identity blocks, but put
per-machine environment information and model identity in a separate
`role: "system"` message within `messages`. That message includes the primary
working directory, platform, shell, OS, current model, and knowledge cutoff.
Default-tool captures also include deferred-tool names, agent descriptions,
skills, and permission-mode guidance there.

Consequently, inspecting only the API's top-level `system` field misses part
of the effective instructions. Each JSON snapshot preserves both `system`
and `messages`; the generated `.system.md` and `.context.md` views keep the
two locations explicit.

Other observed prompt changes include stronger treatment of pasted content,
privacy guidance for external requests, revised memory instructions, updated
model-family information, and instructions to continue acting once the
necessary facts are established.

## Tool schemas and loading

With the same explicitly selected standard tools:

- `Read` adds optional boolean `allow_large`.
- `WebFetch` adds optional nonnegative integer `offset`.
- `Bash` changes its background-timeout and working-directory descriptions;
  its input field names stay the same.
- `Grep` changes glob/output descriptions; its input field names stay the same
  across these two CLI versions.
- The new 5.5 requests include a deferred-loading placeholder, even when
  `ToolSearch` is not in the explicitly selected tool list.

The current Crystal Lattice `Grep` implementation also lacks `-o`, which is
present in both inspected CLI versions. That is a compatibility gap predating
this particular update.

The default inventory changed substantially:

| Profile, Opus 5.5 | 2.1.154 initial tool count | 2.1.346 initial tool count |
|---|---:|---:|
| No tools | 0 | 0 |
| Eight explicitly selected tools | 8 | 9, including placeholder |
| CLI default | 27 | 12, including search and placeholder |
| Default with tool search disabled | 27 | 21 |

In the new default capture, eleven tools are listed as deferred:
`CronCreate`, `CronDelete`, `CronList`, `EnterWorktree`, `ExitWorktree`,
`Monitor`, `NotebookEdit`, `SendMessage`, `TaskStop`, `WebFetch`, and
`WebSearch`. These are still available; their schemas are not in the initial
request.

The eager capture disables tool search using the documented
[`ENABLE_TOOL_SEARCH=false`](https://code.claude.com/docs/en/mcp#scale-with-mcp-tool-search)
setting. It exposes those schemas directly. Compared with the older eager
inventory, the new one includes `ListAgents`, `Monitor`, `ReportFindings`, and
`SendMessage`. `Agent` adds `effort`; `ScheduleWakeup` adds `noop` and `stop`.

`Glob` and `Grep` no longer appear in this controlled eager default inventory,
but remain available when explicitly selected. An inventory difference is not
proof that a built-in was deleted.

Request defaults changed too: the inspected 5.5 cases move from a 32,000-token
output cap and high adaptive effort to a 128,000-token cap, medium effort,
and `thinking.display: "updates"`.

## Compatibility implications and limits

These are request-construction observations from an isolated print-mode CLI
with a custom base URL, fresh config, no MCP servers, no personal plugins,
and bypass-permissions mode. They do not establish interactive-mode behavior,
account-dependent experiments, server acceptance of each model ID, actual
context-window limits, or execution semantics of new tool parameters.

In particular, a captured `<total_tokens>` reminder is a CLI-generated hint,
not independent proof of a model's supported context size.

Production Crystal Lattice tool implementations and prompt templates were not
changed by this inspection. Their established behavior fixtures remain
separate from these versioned observation snapshots. Updating them should use
model-aware prompt selection and matching tool descriptions, then investigate
the runtime behavior of new fields before advertising support.

## Verification

- 38 normalized before/after CLI capture cases completed successfully.
- A real installed-CLI integration test repeats a fake-endpoint capture and
  checks stable normalized system blocks, tools, and messages.
- Fixture tests check privacy normalization and that generated readable views
  match their JSON source.
- The main-request selector has a regression test covering an auxiliary
  title prompt larger than 1,000 characters.