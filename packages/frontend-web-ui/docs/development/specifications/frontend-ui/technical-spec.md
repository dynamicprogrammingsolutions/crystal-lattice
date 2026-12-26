# Web UI technical specification

This is the technical contract of `@crystal-lattice/frontend-web-ui`, the
shared DOM UI, and of the shells that mount it. It describes the current
implementation. Behavior that any Crystal Lattice UI shares is specified in
the portable frontend UI specification under
`docs/development/specifications/frontend-ui/`; this document does not
repeat it.

The document is written in step with the implementation. Its first version
covers the package layout, shell composition, the platform adapter contract,
styling and build, and the layout model. It is extended as more is built.

## Package responsibilities

| Location | Responsibility |
| --- | --- |
| `packages/frontend-web-ui/src/ui/` | Component-library sources on Base UI primitives, styled with Tailwind utilities over the theme tokens |
| `packages/frontend-web-ui/src/theme/` | Theme roles, the reference light values, and the React context that exposes them |
| `packages/frontend-web-ui/src/platform/` | The `PlatformAdapters` contract and the web implementation of it |
| `packages/frontend-web-ui/src/app/` | The application shell: connection, sessions, conversation, message rendering, the composer, and layouts |
| `packages/frontend-web-ui/src/styles/` | The Tailwind entry and the token stylesheet |
| `web/crystal-lattice-web/` | The Web shell: a Vite application that mounts the shared UI with the web adapters |

`packages/frontend-web-ui` is a private, source-only workspace package, like
the other workspace packages: its `main` and `types` point at `src/index.ts`
and it has no build step. The Web shell is a second workspace, declared by the
`web/*` entry of the root `package.json`.

## Shell composition

A shell mounts one component and supplies three things:

```tsx
<CrystalLatticeApp
  adapters={createWebPlatformAdapters()} // storage, link opening, direct backends
  layout={DesktopLayout} // optional; this is the default
  defaultAddress={{ host, port }} // optional; the connect form's initial value
/>
```

A page that the server itself serves (`crystal-lattice --web`) is marked by
the server in its start page, before any script of the page. The Web shell's
entry reads the mark and gives the page its own address, both as the initial
value of the connect form and as the address to connect to by itself
(`autoConnectAddress`). A bundle served from anywhere else carries no mark.

The application package never reads `window`, `navigator`, or another host
global at its module top level. The only place browser APIs are used is the
web implementation under `src/platform/`. A shell whose page cannot reach
servers with `fetch`, such as the Electron renderer and the VS Code webview,
supplies its own `createDirectBackend`; everything else in the package stays
unchanged.

The Electron shell mounts the same component with
`createElectronPlatformAdapters()` and the default layout. Its entry differs
from the Web shell's by the adapters alone. See [Electron shell](#electron-shell).

The VS Code shell mounts the same component with
`createVsCodePlatformAdapters()` and the narrow layout. Its entry differs
from the Web shell's by the adapters and the layout. See
[VS Code shell](#vs-code-shell).

## Platform adapter contract

```ts
interface PlatformAdapters {
  readonly storage: KeyValueStore; // get, set, delete
  readonly createDirectBackend: (baseUrl: string) => AgentBackend;
}
```

- `storage` is the shared SDK's three-method `KeyValueStore`. It holds saved
  connections and preferences.
- `createDirectBackend` returns a backend that talks to one server by its base
  URL. The default uses the shared SDK's `FetchTransport` and
  `RestAgentBackend`.

The contract holds only what the UI needs to function. How the UI looks and
behaves on a host is not in it: a shell replaces whole components through
`components` where it mounts the app (`Layout`, `Markdown`), and gives a
component what it needs through its props. `openExternalUrl` and the members
that were added for links were removed when links moved into each shell's own
Markdown (2026-12-19): a change to a component does not reach the contract.

The web implementation (`createWebPlatformAdapters`) provides:

- **Storage.** IndexedDB, falling back to localStorage when IndexedDB cannot be
  opened, and to memory for the lifetime of the page when neither is usable.
  The choice is made once, on first use. A write resolves when its transaction
  completes.
- **Direct backend.** `FetchTransport` and `RestAgentBackend` with their
  defaults. The SDK's transports call the global `fetch` through a function, so
  they run in a browser as well as in Node and React Native.

The Electron implementation (`createElectronPlatformAdapters`) provides:

- **Storage.** The web storage adapter, under the application's own origin.
- **Link opening.** Through the bridge. The application process opens web
  links only; the adapter throws when it refuses the link.
- **Direct backend.** `RestAgentBackend` over the shared SDK's
  `MessageTransport`. The application process performs the requests.

The VS Code implementation (`createVsCodePlatformAdapters`) provides:

- **Storage.** In the extension host's durable state, reached by host calls.
  A webview's own storage does not outlive it.
- **Link opening.** Through a host call. The extension host opens web links
  only; the adapter throws when it refuses the link.
- **Direct backend.** `RestAgentBackend` over the shared SDK's
  `MessageTransport`. The extension host performs the requests.

## Electron shell

`desktop/crystal-lattice-desktop-electron` is the Crystal Lattice desktop
application for macOS. It has two processes. The renderer holds the shared UI
and the SDK's backend logic. The application process holds the window, the
menu, and everything that touches the system.

**Requests.** The renderer is served from `app://crystal-lattice`, an origin
of its own, and makes no request of its own. A request travels over the
bridge to the application process, which performs it with the shared
`FetchTransport`:

```text
renderer                                               application process
RestAgentBackend ─► MessageTransport ─► bridge ─► MessageRequestHandler ─► FetchTransport ─► server
                    (shared SDK)       preload      reads and checks each
                                                     message
```

`MessageTransport` is the shared SDK's transport for this shape. A request
message carries an id, the server to call, and the request's fields,
including the timeout resolved by the shared rules; the reply carries the
same id and either the response or the error. A request that aborts or times
out sends a cancel message. Request ids come from one counter, so several
transports can share one channel.

**Security boundary.** The renderer is not trusted.

- The window keeps Electron's defaults, written out in `electron/main.ts`
  because the security of the renderer rests on them: context isolation on,
  no Node integration, sandbox on, no `webview` tag.
- The content security policy arrives as a response header of the page. The
  page loads its own files and makes no network connection (`connect-src
  'none'`). No script is inline. Inline `style` attributes are allowed,
  because React writes them.
- The bridge exposes six operations and nothing else: `send`, `onReply`, and
  `openExternalUrl`; and, for the bridge's account, `bridgeCall`, which asks
  the application process for one thing by kind, from a closed list;
  `onBridgeChanged`, which delivers the account's state when it changes there;
  and `bridgeConfiguration`, read once at start, which names the bridge the
  application offers.
- The application process checks every message before it acts. A message
  counts only when it came from the page of the application's own window. A
  request counts only with an `http` or `https` server address without
  credentials, query, or fragment; a path that is absolute and on that server;
  a method the SDK sends; headers without line breaks; and a positive
  timeout. A refused request gets an error reply, so its sender stops
  waiting. Anything else gets nothing.
- The application opens no second window.
- In development the page comes from the dev server, which needs inline
  scripts and a socket. A development policy is applied to the dev server's
  responses only. The packaged renderer never gets it.

**Renderer loading.** `protocol.handle` serves `out/renderer` over the
scheme `app`, registered as standard and secure.

**Storage.** The web storage adapter under the application's origin. Chromium
keeps it in the user-data directory, so saved connections outlive the
application.

**Sign-in through the bridge.** The application offers the bridge when its
build (`MAIN_VITE_BRIDGE_URL`) or its environment (`CRYSTAL_LATTICE_BRIDGE_URL`)
names one; otherwise it connects directly and says nothing of a bridge. The
account lives in the application process (`electron/bridgeService.ts`, over
`createHostBridgeService` of the SDK): the page reads a mirror of its state
and asks for a sign-in, a sign-out, or a server, and carries no token. A
sign-in opens the provider's page in the system browser and receives the
return on a loopback port, `localhost:1455` or, when that is taken, `1457`,
both registered with the provider; the port told to the provider is the one
listened on. The credentials are kept in `bridge-account.json` of the
user-data directory, sealed with the system's protected storage; where that
is not available, the account lasts for the session and nothing is written.
The page's requests to the bridge take the channel every request takes: the
request handler routes them, by the bridge's address, to the transport that
carries what they need. For development and for the tests,
`CRYSTAL_LATTICE_SIGN_IN_OPENER` names a command that opens the sign-in page
in place of the system browser.

**Packaging.** `electron-builder` produces one zip of a universal build, for
Apple silicon and Intel. It is unsigned: `mac.identity` is `null`. The
application id `com.crystallattice.desktop` is provisional until the release
work sets it. The application keeps Electron's default icon.

**Build facts.**

- `electron` is pinned to an exact version. `electron-builder` downloads the
  binaries of that release and refuses a range.
- Electron's binary is downloaded the first time the package is used, not
  when it is installed.
- The shared SDK ships as TypeScript sources, so the build bundles it into
  the application process instead of loading it from `node_modules`.
- The package is CommonJS. A preload script must be a single CommonJS file
  to run in a sandboxed renderer.
- Electron 45 declares Node 22.12, and the package declares the same. It was
  built, tested, and packaged on Node 20.19.5, where npm reports the
  difference as a warning.

## VS Code shell

`vscode/crystal-lattice-vscode` is the Crystal Lattice extension for VS Code.
It has two sides. The page, in a webview, holds the shared UI with the narrow
layout and the SDK's backend logic. The extension host holds the view, the
composition of the page, and everything that touches the system.

**Placement.** One view in the side bar, in a Crystal Lattice container of
the Activity Bar. It can be dragged elsewhere, into the Secondary Side Bar
for example. The command "Crystal Lattice: Open" shows the view and focuses
it. The view keeps its page while it is hidden, so an open conversation and
a draft survive; VS Code documents a memory cost for that.

**Requests.** The page makes no request of its own; its policy allows no
connection. A request travels over the webview's messages to the extension
host, which performs it with the shared `FetchTransport`:

```text
page (webview)                                             extension host
RestAgentBackend ─► MessageTransport ─► messages ─► MessageRequestHandler ─► FetchTransport ─► server
                    (shared SDK)                          reads and checks each
                                                          message
```

This is the arrangement of the Electron shell, with the same two classes of
the shared SDK: `MessageTransport` on the page's side, and
`MessageRequestHandler`, which reads, checks, and performs, on the other.

**Two kinds of message on one channel.** The page and the extension host
exchange transport messages and host calls on the same channel.

| Kind | Carries | Answered with |
| --- | --- | --- |
| Transport message | An id that is a number, and no `kind` | The same id, and the response or the error |
| Host call | A `kind` (`storage.get`, `storage.set`, `storage.delete`, `openExternal`, `settings.get`, `reference.open`, `clipboard.write`, `openInEditor`, `bridge.state`, `bridge.signIn`, `bridge.signOut`, `bridge.authorize`) and an id that is a string | The same `kind` and id, `ok`, and the result or the error |
| Notice | A `kind` (`settings`, `bridge.changed`) and no id: the host tells the page something it did not ask for | Nothing |

Each side routes by that rule, so a reply cannot reach the wrong waiter. A
page waits ten seconds for the answer to a host call, and then gives up.

**Security boundary.** The page is not trusted.

- The page's policy admits the extension's own files for styles, images, and
  fonts; inline style attributes, which React writes; and one script, by its
  nonce. It admits no network connection.
- The extension host composes the page, because the built `index.html`
  cannot be used as it is: its relative references would resolve against
  the webview's own origin. It reads the build's manifest and turns each
  reference into a webview URI. `localResourceRoots` names the page's build
  directory and nothing else.
- Every message is read and checked in `src/hostBridge.ts` before anything
  is done. A host call is answered even when it is malformed, so the page
  stops waiting. A message that is not shaped like anything known gets no
  reply.
- Only `http` and `https` addresses leave the extension host: to call a
  server, or to open a link. Every address passes through the shared
  `parseHttpUrl`.

**Storage.** Saved connections live in the extension's `globalState`, under
a prefix of the store's own, and outlive VS Code.

**Bridge account.** The extension offers the bridge when its setting
`crystalLattice.bridgeUrl` names one (for development and tests, its
environment `CRYSTAL_LATTICE_BRIDGE_URL` does as well), and the direct
connection beside it; without it, the direct connection alone. The account
lives in the extension host, in `src/bridgeAccount.ts`, on the shared host
service: the access and refresh tokens in the extension's `SecretStorage`,
one entry per profile; the installation's id in its `globalState`. The page
reads a mirror of the state and asks for a sign-in, a sign-out, or a server
over the four `bridge.*` host calls, which the handler passes to the service
in the shape the shared contract reads (`bridgeCalls` of the SDK); the host
tells every page when the account changed (`bridge.changed`). A sign-in opens
the provider's page with `vscode.env.openExternal` and waits: the provider
returns to `vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`,
the editor hands that address to the extension's URI handler, and the
handler releases the waiting sign-in. The address is made of the extension's
identity, so the package's publisher is `dynamicprogrammingsolutions`, and
the blueprint registers the address. One service serves the side-bar view
and the editor tab; each page has its own requests
(`MessageRequestHandler` with the bridge's address naming the page's
transport). Built 2026-12-26; `WUI-047`.

**Theme.** The page finds VS Code's theme colors, about 930 CSS custom
properties named `--vscode-*`, and marks its root element. One stylesheet,
`src/webview/theme.css`, maps the shared color roles to them under that
mark: background, surface, text, primary with its label, danger, borders,
the bubbles, and code backgrounds. Colors that come in pairs take VS Code's
pair, so each keeps the contrast its author intended. Roles with no VS Code
counterpart keep their shared value, and a unit test fails when a role is
neither mapped nor listed as kept. Where the theme's variables are absent,
the shared default theme stays. Scroll bars and form controls follow the
theme's kind through `color-scheme`.

**Build and packaging.** esbuild bundles the extension host's side into
`dist/extension.js`, as CommonJS, with `vscode` as the one dependency left
outside. Vite builds the page into `dist/webview/`, with a manifest.
`@vscode/vsce` packages `dist/`, the icon, and the documents into
`release/crystal-lattice-0.0.0.vsix`: 11 files, 141 KB. The build is not
signed. The package names the publisher `dynamicprogrammingsolutions`
(decided 2026-12-25) and the name `crystal-lattice`, so its identity is
`dynamicprogrammingsolutions.crystal-lattice` and a sign-in returns to
`vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`; the blueprint
registers that address as an exact match.

## Connection handling

- A direct connection is a `ManualConnectionRecord` from the shared SDK
  (`id`, `kind: 'manual'`, `name`, `host`, `port`, `lastUsedAt`), stored
  through the SDK's `loadConnections` and `saveConnections` in the
  `clc_connections_v1` key. Records of other kinds are left in storage
  untouched; the UI lists and opens manual records only.
- The base URL is `http://<host>:<port>`, as in the mobile application.
- A new connection is a candidate until `listAgents()` succeeds on it. Only
  then does it become the active backend, replace the previous connection, and
  get its `lastUsedAt` updated. A failed attempt shows the error and leaves the
  current connection active. Each attempt carries a number, so a superseded
  attempt cannot take over.
- An address entered in the form gets the id `manual-<host>:<port>`, so the
  same address is saved once.
- A direct connection that fails says why, in words, and a way that works
  (`describeDirectConnectionFailure`). A browser gives a page one opaque
  failure for every request that never arrived, so the cause is read from what
  else is true. A page loaded over HTTPS cannot reach a server over plain HTTP
  unless it is on the same machine: said without asking. Otherwise one request,
  which any server answers whatever it thinks of the page's origin
  (`mode: 'no-cors'`, five seconds at most), tells whether something answers
  at the address: then the server answered and the page was not admitted, and
  the message names `--cors-origins` with the page's origin and the page the
  server serves itself with `--web`; else nothing answers there, and a page
  that is not on the local network is told that the browser may have kept it
  from it. An answer that is not a success is reported as an address that
  answered, but not as the server. The limit's words and a failure's own words
  are kept. A shell may add a line under the reason (`connectionHint`); the
  Web shell's development page names its proxy there.
- The active connection is held together with its backend, not looked up in the
  saved list, so the two cannot disagree.
- Saved connections are read when the application mounts. Nothing connects
  automatically. A connection made before that read finishes is newer than the
  stored list: it is kept, and the stored ones are added to it.
- The form starts at `localhost:8080`, the mobile application's default, unless
  the shell passes `defaultAddress`.
- The Connect button connects directly; pressing Enter in a field submits the
  form, which does the same.

## Conversation data flow

The conversation view composes the shared SDK hooks and follows the reference
applications:

1. `useChatController({ backend, sessionId, eventsEnabled: true })`.
2. On each new controller: set the history range to `DEFAULT_HISTORY_RANGE`
   (the last fifty messages), call `loadMessages()`, then
   `ensureEventStreamingStarted()` from the loaded cursor.
3. Rendering reads `state.messages` and `state.streamingRow`. The streaming row
   is shown as an in-progress assistant row after the last message once it has
   content or reasoning.
4. `state.activeRequestId` drives the busy state and the request indicator;
   `state.requestError` is shown as an error.

Composer actions:

| Action | SDK calls | Notes |
| --- | --- | --- |
| Send | `clearRequestState()`, `sendMessage({ message, idempotencyKey })` | Enter sends; Shift+Enter adds a line |
| Append | `appendMessage({ role: 'user', content })` | Adds a message without starting a request |
| Resend | `clearRequestState()`, `send({ idempotencyKey })` | Starts a request on the existing history |
| Cancel | `cancelActiveRequest()` | Shown while a request is active; this is a hard cancel |

Every submission carries a fresh `generateIdempotencyKey()` from the SDK. The
draft clears only when the text was consumed. Values that belong to one session
(the submit error, the busy flag, the agent label) are stored with the session
they belong to, so they do not carry over to another session.

When a request in the open session finishes, is cancelled, or fails, the
application reloads the session list, so titles and previews stay current.

## Message rendering

`MessageBubble` dispatches on the message role and uses the SDK's
`selectDisplayContent` and `selectSingleLineContent` for display text.

| Role | Rendering |
| --- | --- |
| `user` | Full-width bubble in the user-bubble background and text roles |
| `system` | Bubble with the shared bubble outline, smaller italic text |
| `tool` | Bubble on the gray surface with the shared bubble outline; header `[index] Tool`; the body is collapsed by default and shows a short hint: the server's single-line summary, or else the first line of the output |
| `assistant` | Content always shown; `metadata.reasoning`, when present, is a separate block that is collapsed by default and previews its first line as `Reasoning: …` |

Bubbles follow the [box standard](#box-standard).
| other | Plain bubble |

All message text is monospace. An expanded block is height-limited to 14rem and
scrolls inside. Markdown is not rendered in this version; content is plain text
with preserved line breaks.

## Agent choice and message range

- **Agent choice.** "New session" creates the session with the server's only
  agent. When the server offers more than one, it opens `AgentPickerDialog`,
  which lists the agents of the shared SDK's agents controller, with their
  titles when the server provides them, and the session is created with the
  chosen identifier. The SDK caches agents by key, so the key names the
  connection: another server is never offered this server's agents.
- **Message range.** The "Message limit" action in the conversation header
  opens `MessageRangeDialog`, the "Message range" dialog of the reference
  applications, with Start (`-50` by default) and End (empty by default).
  Apply loads the range through `setHistoryRangeFromRangeText` and
  `loadMessagesFromRangeText`. The default range goes through
  `setHistoryRange` and `loadMessages`, so it stays the shared
  `DEFAULT_HISTORY_RANGE`. The range text is kept per session for as long as
  the UI runs and is not persisted. The dialog validates both fields, because
  the SDK's range parser treats text that is not a number as an empty field.

## Box standard

Every box follows one standard, so a session row and a message bubble feel
like the same component. The padding inside a box is one named value,
`--cl-box-padding`.

| | Session row box | Message bubble |
| --- | --- | --- |
| Padding inside the box | 8px sides, 6px top and bottom | 8px sides, 8px top and bottom |
| Corner radius | 8px | 8px |
| Space between boxes | 2px | 12px |
| Box edge to the edge of its list | 8px | 8px |
| Text to the edge of its list | 16px | 16px |

The session list has an 8px gutter, and its rows are full-width boxes. The
transcript has a 16px inset. Bubbles reach 8px into it, so a bubble's edge is
8px from the list edge and its text is level with plain assistant text on
both sides: the sides of the text are aligned, not the sides of the elements.

Measured in a real browser on 2026-12-15: session row, user bubble, and tool
bubble. A system bubble uses the same classes as a tool bubble and was not in
the measured session.

## Transcript scrolling

The transcript is a native scroll container with the newest content at the
bottom. It follows new content only while the view is within 80 pixels of the
bottom. Scrolling away stops the following and shows a "Latest" button that
returns to the bottom and resumes following. A newly opened transcript starts
at the bottom.

## Layout model

The views are built once; a layout decides how they are arranged and where the
important actions sit, and the host selects the layout.

```ts
interface LayoutSlots {
  connection: ReactNode; // status, connect form, saved connections
  sessions: ReactNode; // the session list
  conversation: ReactNode; // transcript and composer of the selected session
  connectionStatus?: ReactNode; // a compact status, for an action bar
  newSessionAction?: ReactNode; // the action that starts a session, for an action bar
}
type LayoutComponent = ComponentType<LayoutSlots>;
```

The two optional slots exist for a layout that keeps an action bar. A layout
that shows the connection view all the time does not need them.

The **desktop layout** is the default. A 18rem sidebar holds the connection
area above the session list, beside the conversation. There are no session
tabs and no history or watchlist rail. The Web shell and the Electron shell
use it.

The **narrow layout** (`NarrowLayout`) is for a host with little width, such
as a side panel. An action bar at the top holds three things: the connection
button, which shows the status and opens the connection view; "Sessions",
which opens the session list; and the new-session action, which the
application supplies. The conversation fills the rest. The session list and
the connection view open over it, in a dialog that fills the view, with a
"Back to conversation" bar that closes them. Choosing a session closes the
list. Without an open session, the main area shows the conversation
placeholder, as on the desktop. The views are the same nodes the desktop
layout receives. The VS Code shell uses this layout.

## Theme tokens

- `src/theme/theme.ts` declares the roles. Their names are identical to the
  React Native `Theme` in `packages/frontend-rn-components`; that package has
  a React Native peer dependency, so the roles are declared again here. The
  role and step lists are checked to be exhaustive at compile time.
- `referenceLightTheme` holds the default light values of the reference
  applications.
- `src/styles/tokens.css` declares one custom property per role
  (`--cl-primary`, `--cl-bubble-user-bg`, …) and per typography step
  (`--cl-font-size-message`, `--cl-line-height-message`, …), with the same
  values.
- The component library's semantic variables (`--background`, `--primary`,
  `--border`, …) are mapped onto those roles, so default component styling
  follows the reference colors.
- Components read the theme through `useTheme()`. The default theme is
  `cssVariableTheme`, whose values are `var(...)` references, so overriding the
  custom properties restyles every consumer.
- Tailwind exposes the typography steps as `text-cl-<step>` utilities, each
  with its line height.

Dark mode is not implemented: no dark values are mapped.

## Styling and build

- **Tailwind CSS 4** is configured in CSS. The package stylesheet,
  `src/styles/index.css`, imports Tailwind, `tw-animate-css`,
  `shadcn/tailwind.css`, and the tokens, and declares the package's own
  sources with `@source`. A shell imports this one stylesheet and gets the
  tokens and every utility the package's components use; no shared preset is
  needed.
- **Components** are shadcn/ui sources in the `base-nova` style on Base UI
  (`@base-ui/react`). They are added with the shadcn CLI from the package
  directory; `components.json` maps the `ui` alias to `src/ui`. The CLI's
  `init` requires a framework and does not recognize a source-only package, so
  it was run once with a temporary `vite.config.ts` that was removed afterwards;
  `add` works without it. After adding components, run `format:write`.
- **Imports inside the package are relative.** The `@/` alias in
  `tsconfig.json` exists for the shadcn CLI and TypeScript only: a shell's own
  `@` alias points at the shell's sources, so package code cannot rely on it
  at bundle time.
- **No web font is bundled.** The interface uses the system font stack.
- **Web shell.** Vite with `base: './'`, so the built bundle can be served from
  any origin or path. The first build is about 322 kB of JavaScript (100 kB
  gzipped) and 32 kB of CSS (6.5 kB gzipped).
- **Development proxy.** The server sends no CORS headers, so a page served by
  the dev server cannot call a server on another origin. In development the
  dev server proxies the SDK's API path prefixes (`/agents`, `/application`,
  `/events`, `/server`, `/sessions`, `/api`) to `CRYSTAL_LATTICE_DEV_API`
  (default `http://127.0.0.1:8080`). The shell then prefills the connect form
  with the page's own address, so the UI connects to the dev server, which
  keeps requests same-origin. The dev server says at its start where it
  forwards the API and whether anything answers there: a server picks its own
  port unless `--port` is given, so the default address is often not where it
  is. A built bundle is served statically and keeps the shared default address.

## Toolchain

| Tool | Version | Note |
| --- | --- | --- |
| Node | 20.19.5 | The version in use on the development machine; the repository pins none |
| Vite | 8.4 | Requires Node 20.19 or newer |
| TypeScript | 5.9 | The line the mobile and desktop applications use; typescript-eslint does not support TypeScript 7 yet |
| Tailwind CSS | 4.3 |  |
| React and React DOM | 19.2 | The version already resolved at the repository root |
| Vitest | 4.1 | The current major, 5, requires Node 22 |
| Electron | 45.7 | Pinned exactly, as `electron-builder` requires. Declares Node 22.12 |
| electron-vite | 6 | Builds the application process, the preload script, and the renderer |
| electron-builder | 26 | Packages the universal macOS build |
| VS Code | 1.142.0 | The version the end-to-end tests download, which is also the one installed on the development machine. Stable is 1.151.0. Its extension host runs Node 24 |
| `@types/vscode` | 1.100 | Pinned to the version in `engines.vscode`, so the extension cannot use an API that an older VS Code lacks |
| esbuild | 0.28 | Bundles the extension host's side of the VS Code shell |
| `@vscode/vsce` | 4.1 | Packages the VSIX. Declares Node 22 |
| `@vscode/test-electron` | 3.1 | Downloads VS Code for the end-to-end tests. Declares Node 22 |
| playwright-core | 1.66 | Launches the real application in the end-to-end tests |
| jsdom | 26 | The current major, 31, requires Node 22 |
| ESLint | 10 | With typescript-eslint 8 and eslint-plugin-react-hooks 7 |
| Prettier | 3 |  |

## Quality gates

From the repository root:

| Command | Checks |
| --- | --- |
| `npm run ui:tsc` | Type-check of the package |
| `npm run ui:lint` | ESLint, warnings fail |
| `npm run ui:test` | Component tests in a DOM environment, against stub backends |
| `npm run ui:test:integration` | The production UI against a real server started by the shared harness; needs the repository Python environment |
| `npm run web:tsc` | Type-check of the Web shell, which includes the package sources and the shared SDK sources it imports |
| `npm run web:lint` | ESLint, warnings fail |
| `npm run web:build` | Production build |
| `npm run electron:tsc` | Type-check of the Electron shell, which includes the shared SDK sources it imports |
| `npm run electron:lint` | ESLint, warnings fail |
| `npm run electron:build` | Build of the application process, the preload script, and the renderer |
| `npm run electron:test` | Unit tests of the platform adapters; the tests of the request handler and of the address check live in the shared SDK |
| `npm run electron:test:e2e` | The real application against a real server started by the shared harness; builds first, and downloads Electron on first use |
| `npm run electron:package` | The unsigned packaged macOS build |
| `npm run vscode:tsc` | Type-check of the VS Code shell, which includes the shared SDK sources it imports |
| `npm run vscode:lint` | ESLint, warnings fail |
| `npm run vscode:test` | Unit tests of the page composition, the bridge on both sides, the storage, the adapters, and the theme mapping |
| `npm run vscode:build` | Build of the extension host's side and of the page |
| `npm run vscode:test:e2e` | The real VS Code against a real server started by the shared harness; builds first, and downloads VS Code on first use. With `CRYSTAL_LATTICE_E2E_PACKAGED=1`, it installs the packaged VSIX into a temporary profile instead of loading the sources |
| `npm run vscode:package` | The unsigned VSIX |
| `npm run ui:lint` also rejects `@/` alias imports | Package sources use relative imports; each shell resolves the alias against its own sources, so it breaks there |
| `npm run ui:format`, `npm run web:format`, `npm run electron:format`, `npm run vscode:format` | Prettier check (run `format:write` in a package to fix) |

`noUnusedLocals` and `noUnusedParameters` are deliberately off in both
`tsconfig.json` files: the type-check includes shared SDK sources, which do not
follow those flags. Unused variables are an ESLint concern instead.

## Verification boundaries

- Type-check, lint, format, and the production build pass for both packages.
- **Component tests** (`vitest.config.ts`, DOM environment, stub backends)
  cover the disconnected start, connecting, the failed-connection rule, saved
  connections, the connection-before-load race, session selection and
  creation, Send with an idempotency key, the request indicator, Cancel, the
  history range, role rendering, the collapsed blocks, theme tokens, the web
  storage fallbacks, and the layout boundary.
- **Real-backend tests** (`vitest.integration.config.ts`) render the
  production UI with the production `FetchTransport` and `RestAgentBackend`
  against a server started by the shared harness. They cover connect, a
  created session being listed, the in-progress row during a streamed reply,
  the reply becoming a message, the draft clearing, and a real tool result
  that is collapsed until opened. They run in Node with a DOM added by
  `src/integration/domSetup.ts`: the plain DOM test environment hands the UI
  an `AbortController` whose signal Node's `fetch` rejects, so every real
  request would fail before reaching the server.
- The shared SDK keeps a regression test for the default `fetch` of its
  transports (`packages/frontend-sdk/src/transport/globalFetch.test.ts`). The
  real-browser run showed that a stored, detached `fetch` reference fails in a
  browser; the test reproduces that rule.
- The shared SDK's `MessageTransport` is unit-tested over a recorded channel
  and against a real `FetchTransport` on the other side
  (`packages/frontend-sdk/src/transport/messageTransport.test.ts`).
- The shared SDK's `MessageRequestHandler` and `parseHttpUrl` are unit-tested
  next to the transport
  (`packages/frontend-sdk/src/transport/messageRequestHandler.test.ts`): a
  performed request, a refused message, a cancel, the carried timeout, and
  the address check. The Electron and VS Code shells both use them.
- **Electron unit tests** (`desktop/crystal-lattice-desktop-electron`,
  `vitest.config.ts`) cover the platform adapters over a fake bridge.
- **Electron end-to-end tests** (`vitest.e2e.config.ts`) launch the real
  application with Playwright and a server started by the shared harness.
  They read back the window's security settings, check that the renderer has
  no Node and exactly the three bridge operations, read the engine's own
  statement that the renderer's request was stopped by the policy, complete
  the core loop with a streamed reply, relaunch and find the saved
  connection and the session, and connect to a server on the machine's
  local-network address. They run against the build output, and against the
  packaged application when `CRYSTAL_LATTICE_E2E_PACKAGED` is set.
- The window settings are read with a reader that Electron keeps out of its
  typings. The test fails with a clear message if the reader is gone.
- **Not covered by an automated test:** Append, a failed request's error
  display, scroll following, the keyboard shortcuts, the dev-server proxy, and
  serving the build from a subpath. Their requirement rows say so.
- **Not covered by an automated test in the Electron shell:** opening a web
  link in the system browser, and the application menu. Both need a person.
  The UI shows no link in this version, so a link cannot be clicked; the
  bridge operation can be called from the developer-tools console.
- **VS Code unit tests** (`vscode/crystal-lattice-vscode`) cover the page
  composition, the bridge on both sides, the storage of the extension host,
  the adapters over a fake bridge, and the theme mapping, including that
  every color role of the shared theme is mapped or listed as kept.
- **VS Code end-to-end tests** (`vitest.e2e.config.mts`) launch the VS Code
  build that the test tool downloads, with a temporary profile, and drive
  the workbench and the webview with Playwright against a server started by
  the shared harness. They open the view with the extension's command, read
  the page's policy and every reference, find no Node in the page, check
  that the page's own request is stopped by its policy (the page reports the
  violation, which a cross-origin stop would not), that the background color
  equals the editor's, complete the core loop with a streamed reply, relaunch
  VS Code and find the saved connection and the session, and connect to a
  server on the machine's local-network address. They pass against the
  sources and against the VSIX installed into the temporary profile.
- The end-to-end tests do not touch the VS Code installation or the profile
  of the person running them.
- **Not covered by an automated test in the VS Code shell:** opening a web
  link, the usability at side-panel width, and how the colors look under a
  person's own themes. These need a person.
- **Sign-in through the bridge: in the Web app, and in an automated suite
  on one machine.** The shared core (`packages/frontend-sdk`,
  `BridgeLoginManager`) and the Web app's own flow are driven on the bridge's
  local sign-in environment by its suite,
  `npm run integration:bridge:web-sign-in`: the built page served statically,
  as a published app is, and a real browser; sign in, return to `/sign-in`,
  the account and its servers, a connection through the bridge, that
  server's sessions, a session created, and a sign-in kept over a reload. One
  limit: the provider's session in the browser decides the account, because
  its account API answers no page from another origin. A write through the
  bridge from the page depends on the bridge admitting the
  `Idempotency-Key` header, which it does since 2026-12-24; a hosted bridge
  needs that version. The Electron and VS Code stores and receivers are not
  built.

## Test identifiers

Every row, action trigger, and control carries a `data-testid` derived from an
entity or action identifier. Tests select these; there are no test-only
elements.

| Element | Identifier |
| --- | --- |
| Layout | `layout-desktop` |
| Connection status, form, and action | `connection-status`, `connection-view`, `connection-host`, `connection-port`, `connection-connect`, `connection-error` |
| Active and saved connections | `connection-active-<connection id>`, `connection-saved-<connection id>`, `connection-remove-<connection id>`, `connection-disconnect` |
| Session list | `sessions-view`, `sessions-new`, `sessions-refresh`, `session-row-<session id>` |
| Conversation | `conversation-view`, `conversation-title`, `transcript`, `request-active`, `request-error`, `submit-error`, `scroll-to-bottom` |
| Message | `message-<index>`, with `message-<index>-content` for assistant content |
| Collapsed block | `message-<index>-tool` or `message-<index>-reasoning`, each with `-toggle` and `-content`; the tool block also has `-hint`, the reasoning block `-preview` |
| In-progress reply | `streaming-message` |
| Agent choice | `agent-picker`, `agent-option-<agent id>`, `agent-picker-cancel` |
| Message range | `conversation-message-limit`, `message-range-dialog`, `range-start`, `range-end`, `range-apply`, `range-cancel`, `range-error` |
| Composer | `composer`, `composer-input`, `composer-send`, `composer-append`, `composer-resend`, `composer-cancel` |

## Adjustments after the first looks

Implemented on 2026-12-18 and 2026-12-19, after the user's looks.

**Text roles.** One table, `src/theme/typography.ts`, holds an open set of
roles, each derived from one of two bases (`ui`, `content`) by a rule, two
heading scales, and the two font families. `npm run generate:typography`
writes `src/styles/typography.css` from it: the variables, the rules of the
heading scales, and one style utility per role. A test fails when the file is
out of date. The provider of a theme writes a theme's own lengths as inline
properties on an element that carries the roles, and marks a named heading
scale there. The class merge knows the roles (`src/ui/cn.ts`), so that a role
replaces another size.

**The font family.** The roles set sizes and line heights only. The code
family is set where it belongs: on code, on a message shown as plain text,
and on the Markdown source. Rendered Markdown inherits the page's own family,
which is the workbench's in VS Code. Both Markdown containers used to set the
code family themselves, so everything in Markdown was monospace; the user
asked for the narrower rule on 2026-12-20.

**VS Code font sizes.** The page asks for `window.fontSize` and
`editor.fontSize` with the host call `settings.get` when it starts, and the
host sends them again when either changes. The interface base takes the first,
the content base the second. The content base also follows the webview's own
variable for the editor's font size; the interface base depends on the host.

**Pages and popovers.** The narrow layout has three pages that stay mounted
and are hidden, reached from its action bar; the arrow keys move between
them. The message range and the agent of a new session are popovers
(`src/ui/popover.tsx`), opened next to the control that asked for them.

**The editor tab.** A command and a button in the title bar of the view open
the UI in a tab of the editor area. There is one tab: the command shows the
one that exists, where it is.

**Markdown.** `src/markdown/`: `MarkdownContent` takes a renderer as a prop;
`createDefaultMarkdownRenderer(options)` is the default renderer, with tables,
task lists, highlighted code with a copy button, math, and what is incomplete
closed while a message arrives. It renders to elements and never to raw HTML.
Its options are its own: the pattern for a path in prose, the pattern for a
file name alone, the way to the clipboard, a way to show a web link and a
file reference with the shell's element, and the Markdown library's own
`components`. `Link` is the element of a link: the text it leads to, the
actions in their order (the first that opens is what a click does), an icon,
a look, a detail, a note; the icon and a right click give the actions.

In a table, a word is one unit in a cell: a column is never narrower than
its longest word, the column with long text gets what the others leave, and a
table scrolls only when its longest words do not fit.

**Shells.** Each composes its Markdown in one file and passes it in
`components` where it mounts the app. VS Code keeps what becomes a file
reference in `src/webview/linkRules.ts`, what the host does in
`src/webview/hostActions.ts`, and the two lists of actions in
`src/webview/markdown.tsx`. A file that does not open is reported by VS Code
with one of its own notifications.

## Known limitations and follow-ups

- **Direct connections from another origin.** A page that is not served by the
  server it calls reaches it through the development proxy, through the
  server's `--cors-origins`, or by being served by the server itself
  (`--web`). All three exist; a connection that fails names what was missing.
  A page on the public domain that reaches a server on the local network
  depends besides on the browser's permission, which cannot be exercised here.
- **Unsigned desktop build.** The Electron application is packaged without a
  signature, a disk image, or automatic updates, and it has no release
  identity yet. Signing, notarization, and publication are the release work's.
- **One window, default icon.** The Electron application opens one window,
  keeps Electron's icon, and has no tray integration.
- **Unsigned VSIX.** The VS Code extension is packaged without a signature.
  Its package names the decided publisher, `dynamicprogrammingsolutions`
  (2026-12-25), since its sign-in's return address is made of it; the
  extension's publication is the release work's.
- **The VS Code return depends on the editor's scheme.** The registered
  address is under `vscode://`. An editor with another scheme (VS Code
  Insiders) is told that address too, and the provider refuses it until it
  is registered there.
- **One view, in the side bar.** The VS Code shell has one view and no
  panel in the editor area yet, no status-bar item, and no keybindings or
  settings of its own. The editor tab is decided and planned.
- **Theme mapping awaits judgment.** The colors of the UI follow the VS
  Code theme since 2026-12-15. Whether they look right under a person's own
  themes waits for the first look (`WUI-308`).
- **No link to open yet.** The UI shows no web link in this version, so
  opening one in the system browser (`WUI-202`, `WUI-310`) stays open until
  it does.
- **Plain text.** Markdown is not rendered. It is decided and planned; see
  "Decided adjustments, not implemented".
- **Session list currency.** The list reloads on connect, on manual refresh,
  after creating a session, and when a request settles; it does not update live.
- **Hard cancel only.** The composer's Cancel calls `cancelActiveRequest()`.
  Soft cancellation is not exposed.
- **Primary and danger as text.** After the palette change of 2026-12-13, primary
  used as text measures 3.8:1, the white label on the primary fill 4.0:1, and
  danger as text 3.6:1, where WCAG AA asks 4.5:1 for normal text. Whether those
  values change is an open decision (`WUI-029`). Input outlines measure 1.3:1,
  where WCAG asks 3:1 for the boundary of a control.
- **Fixed-width everywhere.** All message text is fixed-width in this version.
  Code blocks and a plain-text view of message content, where a fixed-width
  font is the expectation, arrive with Markdown (`WUI-030`).
- **Not in this version.** Discovery, bridge, cloud, and embedded
  connections; session actions such as fork, snapshot, and delete; editing or
  deleting messages; session settings; plugins; attachments; dark mode.
