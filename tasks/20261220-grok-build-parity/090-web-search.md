# Web search

Provide `WebSearch` on supported Grok Build configurations.

## Requirements checklist

- [ ] Availability and the model-facing search contract match the agreed provider and protocol combinations.
- [ ] A search returns the agreed summary and source information or an accurate failure through the tool loop.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and open points

The local unified Responses request exposed `WebSearch(search_term, explanation?)` as a function. The corresponding Chat request omitted it. Compare `headless-read.json` with `named-chat.json`. The older `web_search(query, allowed_domains?)` has a different interface.

The capture established the schema only. Determine the search backend, credentials, data handling and observed result format before selecting an implementation. Keep the provider decision separate from the presence of MCP or JavaScript support.
