# Frontend Web UI

This file is the starting point for changes to `packages/frontend-web-ui`.
Read the [README](README.md) for what the package is and how to run it, and
the [technical specification](docs/development/specifications/frontend-ui/technical-spec.md)
for the current design.

## Where things are

- `src/app/connection`, `sessions`, `conversation`, `messages`, `composer`:
  the views. `CrystalLatticeApp.tsx` composes them.
- `src/app/layout`: the layout boundary. `DesktopLayout` is the wide layout.
- `src/platform`: the host boundary. `PlatformAdapters` is the contract;
  `webPlatformAdapters.ts` is the browser implementation.
- `src/theme`: the theme roles, the reference light values, and the React
  context. `src/styles/tokens.css` declares the same values as CSS custom
  properties.
- `src/ui`: primitives from the component library, on Base UI.
- `src/integration`: tests that run against a real server.

## Rules

- **Views do not know their layout.** A view is built once and given to a
  layout as a slot. Anything about arrangement or where actions sit belongs in
  a layout.
- **Nothing host-specific outside `src/platform`.** No `window`, `document`,
  or browser storage in views or the app; they use `PlatformAdapters`, so the
  same code runs under Electron and VS Code.
- **Theme roles, not raw values.** Components read colors and text sizes
  through the theme. `src/theme/theme.test.ts` compares the role names and the
  default values with the React Native theme; keep both in step.
- **Use the shared SDK.** Session, event, connection, range, and display-text
  logic lives in `@crystal-lattice/frontend-sdk`. Do not re-implement it here.
  The SDK caches agents by key: the key must name the connection.
- **Relative imports in package sources.** The `@` alias exists for the
  component-library CLI and is resolved by each shell against its own sources,
  so an alias import breaks the shells' type check and build. The CLI writes
  alias imports: rewrite them after adding a primitive. ESLint rejects them.
- **Stable test identifiers.** Rows, triggers, and dialogs carry `data-testid`
  values derived from entity or action identifiers. Tests select those; there
  are no test-only elements.
- **Plain text for now.** Content is rendered as text. Markdown is a
  requirement that is not started.

- After a change to `src/theme/typography.ts`, run `npm run
generate:typography`. Never edit `src/styles/typography.css` or
  `src/markdown/katex.css` by hand (`npm run prepare:katex` writes the
  second).
- A shell customizes through props and through `components`, the map of the
  components it replaces. Do not add a member to `PlatformAdapters` for
  something only one component needs: the contract holds what the UI needs to
  function (storage, and the way to a server).
- In Markdown, a path in prose is found by the shell's pattern; the shared
  code only parses (`src/markdown/references.ts`).

## Tests

- Component tests (`src/**/*.test.tsx`, run by `vitest.config.ts`) use a DOM
  environment and stub backends. `src/app/CrystalLatticeApp.test.tsx` has the
  stub-backend pattern to copy.
- Real-backend tests (`src/integration/*.integration.test.tsx`, run by
  `vitest.integration.config.ts`) render the production UI against a server
  started by the shared harness. They run in Node with a DOM added by
  `src/integration/domSetup.ts`: the plain DOM test environment provides an
  abort controller that Node's `fetch` rejects.
- A bug fix comes with a regression test that fails without the fix.

## Commands

From the repository root: `npm run ui:tsc`, `npm run ui:lint`, `npm run
ui:test`, `npm run ui:test:integration`, and `npm run ui:format`.

## Documentation

Behavior changes update the [web UI specification](docs/development/specifications/frontend-ui/requirements.md):
each requirement row states its completion, and an automated row links the
test that proves it, by name and with a relative reference to the test file.
Portable requirements live at `docs/development/specifications/frontend-ui/`
at the repository root and carry no completion state there.

Markdown is not formatted by Prettier in this package. Keep tables compact:
padding makes them hard to read in source.
