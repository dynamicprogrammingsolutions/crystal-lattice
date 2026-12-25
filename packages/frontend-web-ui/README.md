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

A direct connection that fails says why, in words, and a way that works. A
browser gives a page one opaque failure for every request that never arrived,
so the cause is read from what else is true:

- Nothing answers at the address: check the host and the port; the server
  prints its address when it starts.
- Something answered, but not as this app's server (an HTTP error).
- The server answered, but admits no page from this page's origin: start it
  with `--cors-origins <origin>`, or open the page it serves itself with
  `--web`. To tell this from nothing answering, the page asks the address
  once more with a request any server answers (`mode: 'no-cors'`).
- A page loaded over HTTPS cannot reach a server over plain HTTP unless it is
  on the same machine.

The limit's words and a failure's own words are kept. A shell may add a line
under the reason (`connectionHint` of `CrystalLatticeApp`); the development
page of the Web shell does, naming its proxy.

### Through the bridge

A shell names the connection types it offers (`connectionTypes`: `direct`,
`bridge`, or both). The connection page shows only those, and says how the
app connects.

A shell that offers the bridge supplies it (`bridge`): the bridge's address,
this installation as the bridge knows it, the shared sign-in core with the
shell's own stores and redirect (`BridgeLoginManager` of the SDK), and a
backend over the bridge. A host whose page cannot reach the bridge itself
supplies the bridge's own calls too (`createControl`). For a browser,
`createWebBridgePlatform` assembles all of it. The connection page then
shows the account: sign in, sign out, and the account's servers; choosing one
connects through the bridge, after the same validation as a direct
connection. A connection through the bridge ends when the account signs out.

A sign-in leaves the page: the provider returns to `SIGN_IN_RETURN_PATH`
(`/sign-in`) of the page's own origin. The route is one level deep on
purpose: the built page addresses its assets relatively, so that it can be
served from any path, and two levels deep they would no longer resolve. The
shell reads the returned address when the page loads, takes the code out of
the address bar, and passes the address to the app as `bridgeReturn`; the
app finishes the sign-in once and shows the outcome in the account section.
Opening the route by hand, with nothing in the query, is no return.

## Documentation

- [Web UI specification](docs/development/specifications/frontend-ui/index.md):
  how the portable requirements apply here, with completion state
- [Technical specification](docs/development/specifications/frontend-ui/technical-spec.md)
- Portable requirements for every Crystal Lattice UI:
  `docs/development/specifications/frontend-ui/` at the repository root
