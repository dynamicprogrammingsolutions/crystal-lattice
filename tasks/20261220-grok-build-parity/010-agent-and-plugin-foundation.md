# Grok Build agent and plugin foundation

Provide the Crystal Lattice entry point for Grok Build and the shared request contract used by its tools and instructions.

## Requirements checklist

- [ ] An application session can select the agreed Grok Build environment and send a correctly structured request through the selected provider.
- [ ] The model sees the enabled capabilities in the expected order, with the corresponding descriptions, schemas and result encoding. Existing profiles retain their agreed behavior.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

## Compatibility decisions

Settle the target release, supported protocols, model selection and compatibility of the existing `grok` profile. The recommended starting point is a separate `plugins/grok-build-tools` package and selectable profile for unified 2.0.25 on Responses. The current Grok package derives from `@vibe-kit/grok-cli`.

This task owns the base request, tool registration, protocol-specific formatting and the ability to add context and change available tools. Individual capabilities own their schemas, behavior and dynamic instructions. The application can load a partially available set without advertising tools that have no implementation.

## Evidence

Compare `interactive.json`, `named-chat.json` and `headless-read.json` under the versioned capture directory described in the parent. Responses uses native items and call IDs. Unified Chat encoded text results one additional time in the recorded examples. Check existing provider support before proposing a new adapter.
