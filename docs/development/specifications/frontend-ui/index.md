# Frontend UI

Status: Portable requirements written from the reference implementations and
extended in step with the web-based UI. This specification records no
completion state.

The frontend UI specification states what any Crystal Lattice UI must do. It
is portable because more than one frontend implements it: the React Native
mobile and desktop applications, and the web-based UI family.

Several frontends may implement one requirement, so a requirement has no
single completion state here. Each UI records how it applies the portable
requirements, its technical details, its platform-specific requirements, and
its own completion in its own specification. The web-based UI keeps its
specification at
`packages/frontend-web-ui/docs/development/specifications/frontend-ui/`.

- [Requirements](requirements.md): the numbered portable requirements

## Sources

| Kind | Source |
| --- | --- |
| Primary reference | `mobile/crystal-lattice-control-rn`: `App.tsx`, `src/ConnectedRoot.tsx`, `src/SessionsScreen.tsx`, `src/SessionChatScreen.tsx`, `src/components/MessageBubble.tsx`, and its `AGENTS.md` |
| Secondary reference | `desktop/crystal-lattice-control-desktop-rn`: the multi-pane shell with session tabs |
| Shared code | `packages/frontend-sdk`, `packages/frontend-sdk-react`, and the shared `Theme` in `packages/frontend-rn-components` |
| Decisions | The Crystal Lattice web UI task records the approved layout model |

The specification is written in step with the implementations. A requirement is
added when its behavior is understood from a reference implementation or
approved as a decision; this first version covers the core loop: connecting,
sessions, the transcript, the composer, theme tokens, and test identifiers.

## Scope

In scope: surfaces and navigation, the layout model, the connection entry
points, message rendering, transcript behavior, the composer, theme tokens,
and test identifiers.

Specified elsewhere and referenced, not repeated:

- [Frontend connection lifecycle and offline connectivity](../frontend-connection-lifecycle/index.md)
- [Chat transcript navigation](../chat-transcript-navigation/index.md): history ranges and jumping to a message
- [Action displays](../action-display/index.md)
- [Notifications](../notifications/index.md)

Not yet covered: session settings, plugins, attachments, session actions such
as fork, snapshot, and delete, agent switching in an open session, and search.

## Model

- **Surface.** One of the three areas of a UI: connection, sessions, and
  conversation.
- **View.** The content of a surface. Views are built once.
- **Layout.** The arrangement of the views in a window, and the placement of
  the important actions. The host selects a layout.
- **Transcript.** The ordered messages of the open conversation, newest at the
  bottom, followed by the composer.
- **Block.** A collapsible part of a message: tool output, or an assistant
  message's reasoning.
- **In-progress row.** The assistant reply while its request is running,
  before it exists as a message.

## Behavior

### Surfaces and navigation

A UI has a connection surface, where the user reaches a server; a sessions
surface, listing the sessions of the active connection; and a conversation
surface, showing one open conversation. The mobile application shows them as
separate screens with tab navigation; the desktop application shows them as
panels and a conversation pane. A window shows one conversation at a time.

### Layout model

Views do not know how they are arranged. A layout takes the views and decides
where each one goes and where the important actions sit, and the host selects
the layout for its window. A wide window shows the session list and the
conversation together. A narrow host, such as a side panel, cannot, so its
layout places the important actions at the top.

### Connection

A UI connects through the connection model of the frontend connection
lifecycle specification. It lists saved connections, lets the user enter a
server address, and validates a new connection before it replaces the current
one. A direct connection is identified by a host and a port.

### Message rendering

Each message is rendered by a role-specific renderer. Assistant and user
content is rendered as Markdown; the other roles as plain text. Tool output
and reasoning are blocks that are collapsed by default and keep their place in
the transcript when expanded.

### Transcript

The transcript is newest at the bottom. It follows new content only while the
user is at the bottom. While a reply is being produced, its text and reasoning
are visible as an in-progress row.

### Composer

The composer submits a message, which appends it to the session and starts a
request. It also lets the user append without starting a request, start a
request on the existing history, and cancel the active request.

### Theme tokens

A UI reads every color and every text size through theme roles, so a theme
change restyles it without touching components. The color roles and the
typography steps are the same in every frontend:

- Color roles: `background`, `backgroundAlt`, `surface`, `surfaceAlt`,
  `primary`, `primaryMuted`, `border`, `divider`, `text`, `textSecondary`,
  `textMuted`, `textOnPrimary`, `danger`, `dangerMuted`, `success`,
  `successMuted`, `highlight`, `warning`, `warningMuted`, `notification`,
  `notificationMuted`, `message`, `bubbleUserBg`, `bubbleUserText`,
  `bubbleSystemBorder`, `bubbleToolBg`, `modalBackdrop`, `inlineCodeBg`,
  `codeBlockBg`, `navBarBg`, `navBarBorder`, `navIconActive`, `navIconInactive`.
- Typography steps, each with a font size and a line height: `tiny`, `small`,
  `secondary`, `normal`, `message`, `large`, `title`, `screenTitle`,
  `display`, `code`.

### Test identifiers

Production rows, action triggers, and dialog controls carry stable test
identifiers based on entity or action identifiers, so a test selects what a
user sees. Tests do not get their own copies of the UI.

## Platform facts

These are properties of the host platforms, not requirements or completion
state. They decide what a shell must provide.

| Capability | Browser page | Electron | VS Code webview |
| --- | --- | --- | --- |
| Durable key-value storage | IndexedDB or localStorage | As a browser page, or through the main process | Extension host state; webview state is not reliably persisted |
| Request to a server | `fetch`, subject to the mixed-content and cross-origin rules of the page's origin | From the renderer, or proxied from the main process | Through the extension host |
| Open an external URL | A new tab | The system browser | The editor's external-link API |
| Receive a login redirect | A registered redirect URI per application origin | A registered custom scheme | A URI handler; the URI depends on the publisher identity |
| Loopback receiver for session browser authentication | Not available | The main process | The extension host |

## Ownership

| Responsibility | Owner |
| --- | --- |
| This specification | Cross-package; extended in step with each UI |
| Reference behavior | `mobile/crystal-lattice-control-rn`, then `desktop/crystal-lattice-control-desktop-rn` |
| Shared building blocks | `packages/frontend-sdk`, `packages/frontend-sdk-react`, `packages/frontend-rn-components` |
| Web-based UI application of this specification | `packages/frontend-web-ui/docs/development/specifications/frontend-ui/` |
