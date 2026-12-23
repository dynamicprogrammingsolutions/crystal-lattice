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

A requirement states an expectation a user can check, not how it is met.
Colors, fonts, and spacing are left to each frontend unless the choice is the
expectation itself, as with code blocks. Qualities such as legibility and
customizability are stated as nonfunctional requirements.

## Sources

| Kind | Source |
| --- | --- |
| Primary reference | `mobile/crystal-lattice-control-rn`: `App.tsx`, `src/ConnectedRoot.tsx`, `src/SessionsScreen.tsx`, `src/SessionChatScreen.tsx`, `src/components/MessageBubble.tsx`, and its `AGENTS.md` |
| Secondary reference | `desktop/crystal-lattice-control-desktop-rn`: the multi-pane shell with session tabs |
| Shared code | `packages/frontend-sdk`, `packages/frontend-sdk-react`, and the shared `Theme` in `packages/frontend-rn-components` |
| Decisions | The Crystal Lattice web UI task records the approved layout model |

The specification is written in step with the implementations. A requirement is
added when its behavior is understood from a reference implementation or
approved as a decision. This first version covers the core loop: connecting,
sessions, the transcript, the composer, and the theme. Its wording is a first
draft: each view still needs its own pass against the reference implementation
to state the real rules, such as what a session row shows when a title or a
subtitle is missing. The nonfunctional requirements are new in this version
and await review.

## Scope

In scope: surfaces and navigation, the layout model, the connection entry
points, message rendering, transcript behavior, the composer, the theme
contract, and nonfunctional qualities.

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
- **View.** The content of a surface.
- **Layout.** The arrangement of the views in a window, and the placement of
  the important actions.
- **Transcript.** The ordered messages of the open conversation, newest last,
  followed by the composer.
- **Block.** A collapsible part of a message: tool output, or an assistant
  message's reasoning.
- **In-progress row.** The assistant reply while its request is running,
  before it exists as a message.

## Design principles

These are not requirements. They are how the known frontends are built, and
what a new frontend is advised to follow.

- **Views are separate from layout.** Views are built once. A layout takes the
  views and decides where each one goes and where the important actions sit.
  A host selects the layout for its window, so a wide desktop window and a
  narrow side panel can present the same views.
- **The theme is the only source of colors and text sizes.** Components read
  theme roles, never raw values, which is what makes a theme change restyle a
  whole UI.
- **Stable test identifiers.** Production rows, action triggers, and dialog
  controls carry test identifiers based on entity or action identifiers, so a
  test selects what a user sees and no test-only copies of the UI are needed.

## Behavior

### Surfaces and navigation

A UI has a connection surface, where the user reaches a server; a sessions
surface, listing the sessions of the active connection; and a conversation
surface, showing one open conversation. The mobile application shows them as
separate screens with tab navigation; the desktop application shows them as
panels and a conversation pane.

### Layout model

A wide window shows the session list and the conversation together. A narrow
host, such as a side panel, cannot, so its layout keeps the important actions
at the top. There the conversation, the sessions, and the connection are
pages of their own, and a choice that changes one value opens next to its
control.

### Connection

A UI lists saved connections, lets the user enter a server address, and
validates a new connection before it replaces the current one. An attempt
that gets no answer ends within a limit, with a reason, and an attempt in
progress can be stopped (`FUI-045`). Everything else about connections is
specified by the frontend connection lifecycle specification.

### Message rendering

Each message is rendered for its role, and its content is always shown. User
and assistant content is Markdown, rendered as it arrives. A link can be
shown, copied, and opened the way the platform offers (`FUI-044`). Nothing in
a message is executed, and where the host has an editor, a file reference in
a message opens the file. Tool output and reasoning are blocks that are
collapsed by default and keep their place in the transcript when opened.

### Transcript

The transcript is newest at the bottom. It follows new content only while the
user is at the bottom. While a reply is being produced, its text and reasoning
are visible.

### Composer

The composer submits a message, which appends it to the session and starts a
request. It also lets the user append without starting a request, start a
request on the existing history, and cancel the active request.

### Theme tokens

The color roles and the text roles are the same in every frontend:

- Color roles: `background`, `backgroundAlt`, `surface`, `surfaceAlt`,
  `primary`, `primaryMuted`, `border`, `divider`, `text`, `textSecondary`,
  `textMuted`, `textOnPrimary`, `danger`, `dangerMuted`, `success`,
  `successMuted`, `highlight`, `warning`, `warningMuted`, `notification`,
  `notificationMuted`, `message`, `bubbleUserBg`, `bubbleUserText`,
  `bubbleSystemBorder`, `bubbleToolBg`, `modalBackdrop`, `inlineCodeBg`,
  `codeBlockBg`, `navBarBg`, `navBarBorder`, `navIconActive`, `navIconInactive`.
- Bases of the text sizes, which a frontend sets from what its host offers:
  `ui`, for the text around the content, and `content`, for message and
  Markdown text.
- Text roles, an open set. Each has a font size and a line height derived
  from one base. The ten that every frontend has: `tiny`, `small`,
  `secondary`, `normal`, `large`, `title`, `screenTitle`, `display`, and, on
  the `content` base, `message` and `code`. The Markdown roles follow the
  `content` base: `markdownBody`, `markdownH1` to `markdownH6`. New roles
  are added to the set, not to components.
- Heading scales for the Markdown headings: six multiples of the `content`
  base. A normal scale and a flatter one are named; a frontend or a setting
  may choose.

## Platform facts

These are properties of the host platforms, not requirements or completion
state. They decide what a shell must provide.

| Capability | Browser page | Electron | VS Code webview |
| --- | --- | --- | --- |
| Durable key-value storage | IndexedDB or localStorage | As a browser page, in the application's own directory; or through the main process |  Kept by the extension host, in state that outlives the editor; a webview's own storage does not outlive it  |
| Request to a server | `fetch`, subject to the mixed-content and cross-origin rules of the page's origin | From the main process. A page on the application's own origin cannot read the response of a server that sends no CORS header, on loopback and on the local network alike |  From the extension host, which runs Node with a global `fetch` and sits outside the browser's cross-origin and mixed-content rules. The webview's policy allows the page no connection  |
| Open an external URL | A new tab | The system browser |  The editor's external-link API, called from the extension host  |
| Receive a login redirect | A registered redirect URI per application origin | A registered custom scheme | A URI handler; the URI depends on the publisher identity |
| Loopback receiver for session browser authentication | Not available | The main process | The extension host |
| Keep page content from the network and the system | The page's own origin and its content security policy | The renderer's content security policy, a narrow bridge, and a second check in the main process |  The webview's content security policy, the messages it exchanges with the extension host, and a second check there  |
| Colors of the host's theme | Not available to a page | Not available | About 930 theme colors reach the webview as CSS custom properties named `--vscode-*`, and the page's body is marked light, dark, or high contrast |
| Typing in a text field of the page | Reaches the page | Reaches the page | Reaches the page: Enter, Shift+Enter, and Tab included |
| Font size settings of the host | None of its own; the page follows the browser's zoom | None of its own; the page follows the application's zoom | `window.fontSize` for the text around the content, which the extension host must read, because it does not reach the webview; `editor.fontSize` for message text, which reaches the webview as a variable |
| Editor that can open a file reference | None | None | Yes: the extension host opens the file and places the cursor |
| The UI in a window of its own | A browser window | An application window | An editor tab can be moved into a window of its own; a view in the side bar cannot |

## Ownership

| Responsibility | Owner |
| --- | --- |
| This specification | Cross-package; extended in step with each UI |
| Reference behavior | `mobile/crystal-lattice-control-rn`, then `desktop/crystal-lattice-control-desktop-rn` |
| Shared building blocks | `packages/frontend-sdk`, `packages/frontend-sdk-react`, `packages/frontend-rn-components` |
| Web-based UI application of this specification | `packages/frontend-web-ui/docs/development/specifications/frontend-ui/` |
