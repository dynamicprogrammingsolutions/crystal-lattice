# Tool Schema Control

Inspect the tools advertised to a model and edit descriptions or availability.
The feature ID is `tool_schema_control`. Load the package with
`path:${env:BUILTIN_PLUGINS}/tool-schema-control` or register
`tool_schema_control.ToolSchemaControl` in an SDK application.

## Configure a tool

```json
{
  "tool_schema_defaults": {
    "Search": {
      "description": "Search the workspace.",
      "parameter_descriptions": {"query": "Search text"}
    }
  },
  "tool_schema_overrides": {
    "Search": {"parameter_descriptions": {"query": "An exact phrase"}},
    "Upload": {"enabled": false}
  }
}
```

The tool supplies the callable schema. The configured defaults replace specific
fields, then explicit edits win. In this example `Search` keeps its default
description and advertises `An exact phrase` for `query`. `Upload` is hidden.
Tool execution permissions are unchanged. `disable_all_tools` takes precedence.

Use a tool name when it is unique. For a qualified entry, give it a unique
label and add `"selector": {"plugin_name": "files", "tool_name": "Search"}`.
A simple input name selects a top-level property. A JSON Pointer such as
`/properties/files/items/properties/path` selects an existing nested field.
Only description text changes. A grammar tool supports its own description.
Provider-managed tools can be hidden but have read-only definitions.

## Inspect and reset

Open **Inspect tools** in the session actions, or run `/tools` in the
interactive terminal. Both use the current session. A new terminal session
stays unsaved until you perform an operation that persists it.

For a saved session, use its ID with the same configuration and session store
as the running application.

```bash
crystal-lattice tools --session SESSION_ID
crystal-lattice tools --session SESSION_ID --format json
crystal-lattice tools --session SESSION_ID --help
```

The default text output is the YAML display. JSON returns the action's `data`
object, with `tools`, `provider_tools` and `inactive` at the top level. The
command is available when Tool Schema Control is active for that session.
Inspection uses its selected model and saved overrides. Provider model
catalog discovery may still run. Inspection does not execute tools, append
messages or update the session.

For programmatic access through the action API, call `inspect_tools` on
`tool_schema_control`. The read-only action returns a display and structured
`data.tools`, `data.provider_tools` and `data.inactive` fields. The provider
view uses request preparation without sending an inference request.

The mobile and desktop action opens a text display. Each entry under `tools`
shows its name, contributing plugin when known, provider format and `schema`.
The YAML display preserves multiline descriptions and nested constraints.
`unavailable_tools` lists names and owners separately. `inactive_settings`
identifies configured entries with no matching tool. An empty `tools: []`
means the prepared request advertises no tools. The provider view omits
private options.

Keep permanent model-specific settings in `tool_schema_defaults`. In trusted
configuration, a description can use a runtime template. Session and request
overrides are data. Updating `tool_schema_overrides` replaces the whole map.
Read the existing stored edits, keep unrelated entries and remove just the
field being reset. Delete the setting override when the map is empty to
restore the current configured value.
