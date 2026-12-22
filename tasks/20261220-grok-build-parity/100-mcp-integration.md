# MCP tool and resource integration

Expose configured Model Context Protocol servers through Grok Build’s discovery, invocation and resource functions.

## Requirements checklist

- [ ] The model can discover and invoke permitted tools through `GetMcpTools` and `CallMcpTool`.
- [ ] The model can list and fetch authorized resources through `ListMcpResources` and `FetchMcpResource`, with the appropriate result and error formats.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Recommendation and open points

`plugins/mcp-shared` already manages transport, discovery, execution and runtime reuse. `plugins/mcp-runtime-app` exposes runtime status. Keep Grok-specific filtering, parameter spelling such as `toolName` and `downloadPath`, and observation formatting with the tool integration.

The unified `tools.json` records schemas. Directly establish discovery, resource handling, permission and output behavior before adopting defaults. JavaScript host calls are a separate consumer of MCP services.
