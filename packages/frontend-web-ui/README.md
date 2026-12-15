# Frontend Web UI

`@crystal-lattice/frontend-web-ui` is the shared web-based UI of Crystal
Lattice: the views, layouts, and theme that the Web shell mounts, and that the
Electron and VS Code shells will mount. It is built on the shared frontend SDK
and its React bindings.

Status: first version. It completes the core loop in a browser:

- connect to a server by address, with saved connections;
- list sessions, and create a session with the chosen agent;
- read a transcript with streamed assistant, tool, and reasoning content;
- set the loaded message range;
- compose, send, append, resend, and cancel.

Content is plain text. Markdown, the narrow layout, and the Electron and VS
Code shells are not implemented.

## Use it

A host supplies platform adapters and, optionally, a layout and a default
address:

```tsx
import { CrystalLatticeApp, createWebPlatformAdapters } from '@crystal-lattice/frontend-web-ui';
import '@crystal-lattice/frontend-web-ui/src/styles/index.css';

export function App() {
  return <CrystalLatticeApp adapters={createWebPlatformAdapters()} />;
}
```

- `adapters` is the host's storage, link opening, and direct-backend factory.
  `createWebPlatformAdapters()` is the browser implementation.
- `layout` arranges the views. The default is the desktop layout, with the
  session list beside the conversation.
- `defaultAddress` is where the connect form starts. The default is
  `localhost:8080`.

The package ships TypeScript sources; the shell's bundler compiles them. The
Web shell is at `web/crystal-lattice-web`.

## Develop

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run ui:tsc` | Type-check |
| `npm run ui:lint` | ESLint; warnings fail |
| `npm run ui:test` | Component tests in a DOM environment, against stub backends |
| `npm run ui:test:integration` | The production UI against a real server started by the shared harness |
| `npm run ui:format` | Prettier check; run `format:write` in the package to fix |

The real-backend tests need the repository Python environment: they start a
server with the credential-free providers the shared harness provides.

## Documentation

- [Web UI specification](docs/development/specifications/frontend-ui/index.md):
  how the portable requirements apply here, with completion state
- [Technical specification](docs/development/specifications/frontend-ui/technical-spec.md)
- Portable requirements for every Crystal Lattice UI:
  `docs/development/specifications/frontend-ui/` at the repository root
