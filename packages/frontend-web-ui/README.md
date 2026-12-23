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

User and assistant content is Markdown, rendered by the parts described under
[Markdown and links](#markdown-and-links). The wide layout and the narrow one
are both in this package; a shell selects one.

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
- `autoConnectAddress` is an address the host already knows: the UI connects
  to it once, the first time it is given, and not again after a disconnect.
  The VS Code shell uses it for the server of the workspace.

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

## Text roles

`src/theme/typography.ts` is the one table of text roles. Each role has a
size and a line height derived from one of two bases, `ui` and `content`.
After a change to the table, run `npm run generate:typography`: it writes
`src/styles/typography.css`, and a test fails while the file is out of date.

## Markdown and links

- `MarkdownContent` renders the Markdown of a message; it takes a `renderer`
  as a prop.
- `createDefaultMarkdownRenderer(options)` is the default renderer. Its
  options are its own: the pattern for a path in prose, the pattern for a
  file name alone, the way to the clipboard, a way to show a web link and a
  file reference with the shell's element, and the Markdown library's own
  `components`.
- `Link` is the element of a link. Give it the text it leads to, its actions
  in their order, an icon, and a look; the first action that opens is what a
  click does.
- A shell passes `components` where it mounts the app, to replace a whole
  component by name (`Layout`, `Markdown`). There is no interface between a
  shell and the UI for each thing a shell may customize.

## Connecting

An attempt to connect waits ten seconds for the server's answer; one that
gets none ends with the reason, and the connection in place stays. While an
attempt is in progress, the connection page offers "Stop". A shell may set
the limit for its own use: `useConnection(adapters, { connectTimeoutMs })`.

## Documentation

- [Web UI specification](docs/development/specifications/frontend-ui/index.md):
  how the portable requirements apply here, with completion state
- [Technical specification](docs/development/specifications/frontend-ui/technical-spec.md)
- Portable requirements for every Crystal Lattice UI:
  `docs/development/specifications/frontend-ui/` at the repository root
