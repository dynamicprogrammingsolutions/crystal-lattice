# Claude Tool Capability Defaults

Keep client web tools and visual file reads explicit per-agent choices in
`claude-tools`, so direct Anthropic uses its provider-native web tools without
the user disabling competing tools.

## Requirements checklist

- [x] The package's client WebSearch and WebFetch plugins are disabled by
  default. The maintained direct Anthropic agent does not opt in; the
  eligible `claude-tools` profiles opt in explicitly.
- [x] `Read` does not return direct images or rendered PDF pages by default.
  Only the maintained Claude profiles opt in. Text and notebook reads remain
  available with the visual capability disabled.
- [x] With the updated direct Anthropic configuration, a normal provider
  request can use native search and fetch without manually disabling either
  client tool.

Parent Task: tasks/20261016-provider-login-experience/000-main.md

## Scope and supporting details

- Owns the `claude-tools` package and its consumers in the maintained default
  configuration. The iOS embedded runtime uses a separate tool package; its
  web-tool defaults are unchanged. The OpenRouter `glm` profile uses a
  different tool family and is unaffected.
- Independent of the iOS Local provider settings work. No change to the
  native server tools or to image attachments is required.

## Execution plan

Status: Approved

Use the existing plugin `default_enabled` and agent `enabled_plugins`
mechanism. Explicitly opt in to both client web tools for `claude-openrouter`,
`glm-ollama`, `deepseek-ollama`, and `zai`; keep `claude-anthropic` opted out
and remove its unused client-search config. Keep `Read` registered for text
and notebooks, and enable its `claude_read_images_enabled` capability only
on `claude-anthropic` and `claude-openrouter`.

### Implementation decisions and open questions

- The same flag gates direct images and PDF page rasterization so disabled
  profiles cannot receive an image indirectly through `Read`. PDF metadata
  remains available. Do not migrate explicit user or session overrides.
- No open requirement question.

### Documentation

- Document both opt-ins and the expected change for custom
  `claude-tools` agents in the package README.

### Task checklist

- [x] Implement the tool defaults, maintained agent opt-ins, and README
  update.
- [x] Run the plugin and focused effective default-config tests.
- [x] Verify the provider request and citation pipeline over a local HTTP
  fixture with neither competing client plugin opted in; check that explicit
  opt-in is still supported.
- [x] Review and commit the focused tool-default change separately from
  local-provider settings.
- [x] Confirm the effective direct Anthropic native-web path from the focused
  application fixture, hosted server-web-tool evidence, and accepted product
  use. A separate packaged-CLI acceptance run is not required.

### Requirement verification

- Check effective plugin selection for every maintained `claude-tools` agent
  and test `Read` outputs with and without the visual capability, including
  text and notebooks.
- The focused application fixture proves that the maintained direct Anthropic
  profile sends native search/fetch with neither client plugin opted in,
  preserves citations and native history, and supports a same-session
  follow-up. Hosted server-web-tool and accepted login/product-use evidence
  cover the real provider path. The user explicitly closed this task without
  requiring a separate packaged-CLI acceptance run.

## Implementation Notes

- 2026-11-19: In-worktree implementation is not yet committed. The full
  `claude-tools` suite passed (162), as did focused effective default-config
  checks (17). Both native-web HTTP fixture cases passed, including the
  no-opt-in request, citation normalization, and same-session follow-up.
  The source CLI starts and displays its help, but the packaged CLI and the
  real hosted request with the new defaults remain unverified.
- December 1, 2026: Commit verification passed all 187 selected Claude-tool
  and default-config tests, with 13 integration tests deselected by the
  package's default marker selection. Ruff passed for the affected Python
  files. Packaged CLI and real hosted native-web verification remain pending.

## Completion Notes

- Outcome: completed in commit `ccc28b30`. Client WebSearch/WebFetch and
  visual `Read` behavior are explicit per-agent opt-ins; the maintained direct
  Anthropic profile does not opt into competing client web tools.
- Evidence: 187 selected Claude-tool/default-config tests passed at commit
  verification. The local application fixture proves native search/fetch,
  citations, retained native history, same-session continuation, and explicit
  client-tool opt-in behavior. Separate hosted server-web-tool acceptance and
  real product login/search use are already recorded in their owning tasks.
- December 2, 2026: The user accepted the accumulated evidence and removed the
  separate packaged-CLI acceptance checkpoint. Any issue discovered during
  ordinary product use can be handled as a later follow-up rather than keeping
  this task open.
- No implementation, automated test, or maintained-documentation gap remains
  in this task.
