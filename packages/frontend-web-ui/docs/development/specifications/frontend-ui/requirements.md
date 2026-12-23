# Web UI requirements

Each row that references an `FUI-###` applies that portable requirement to the
web-based UI. Platform-specific requirements follow in their own sections. The
state vocabulary is defined in the [specification](index.md#state-vocabulary).

A state describes the complete requirement. Partial evidence is recorded in
the evidence column without promoting an incompletely covered requirement to
verified. Where verification is automated, the evidence links the test that
proves it, by its name. The links are relative references to the test files;
the documentation site build turns them into repository links.

## Surfaces and navigation

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-001 | Applies FUI-001. The shared UI renders the connection, sessions, and conversation views; the layout places them. | Implemented | Automated | Documented | [starts disconnected with the shared default address](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-002 | Applies FUI-002. A row shows the session's presentation title, or its id, and its preview. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-003 | Applies FUI-003. Selecting a row opens the conversation, and the open session's row is marked current. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-004 | Applies FUI-004. A new session becomes the open conversation. | Implemented | Automated | Documented | [creates a session through the backend and selects it](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-005 | Applies FUI-005. With one agent the session is created with it; with more, "New session" opens a picker and the session is created with the chosen agent. | Implemented | Automated | Documented | [creates the session directly when the server offers one agent](../../../../src/app/CrystalLatticeApp.test.tsx); [lets the user choose the agent when the server offers more than one](../../../../src/app/CrystalLatticeApp.test.tsx); [creates nothing when the agent picker is cancelled](../../../../src/app/CrystalLatticeApp.test.tsx); [offers the agents of the new connection, not those of the previous one](../../../../src/app/CrystalLatticeApp.test.tsx) |

## Layout model

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-006 | Applies FUI-006. The desktop layout shows the session list and the conversation at the same time. | Implemented | Human verified | Documented | First-look checkpoint, 2026-12-13 |
| WUI-007 | Applies FUI-007. A narrow layout with the important actions at the top, for the VS Code shell. | Implemented | Automated | Documented | [the layout and its pages](../../../../src/app/layout/NarrowLayout.test.tsx), and [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-031 | Applies FUI-031. In the narrow layout, the conversation, the sessions, and the connection are pages of their own, reached from the action bar, and each keeps its place. | Implemented | Automated | Documented | [the pages of the narrow layout](../../../../src/app/layout/NarrowLayout.test.tsx), and [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-032 | Applies FUI-032. The message range and the agent of a new session open next to their control, and the conversation stays in place behind them. | Implemented | Automated | Documented | [the popover](../../../../src/ui/popover.test.tsx) and [the layout with both of them](../../../../src/app/layout/NarrowLayout.test.tsx); [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) reads the place of one in the real view |

## Connection

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-008 | Applies FUI-008. A candidate connection is validated before it replaces the current one; a failure reports why and changes nothing. | Implemented | Automated | Documented | [keeps the current connection when a new one fails, and shows why](../../../../src/app/CrystalLatticeApp.test.tsx); [rejects an invalid port before contacting any server](../../../../src/app/CrystalLatticeApp.test.tsx); [stays connected when a connection is made before saved connections finish loading](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-009 | Applies FUI-009. Saved connections are listed and reopen; a direct connection is a host and a port. | Implemented | Automated | Documented | [saves the connection and offers it again on the next start](../../../../src/app/CrystalLatticeApp.test.tsx) |

## Message rendering

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-010 | Applies FUI-010. A message of any role shows its content. | Implemented | Automated | Documented | [renders a system message and an unknown role without dropping content](../../../../src/app/messages/MessageBubble.test.tsx) |
| WUI-011 | Applies FUI-011. Display text comes from the shared SDK's `selectDisplayContent`. | Implemented | Automated | Documented | [prefers the server display text over the raw content](../../../../src/app/messages/MessageBubble.test.tsx) |
| WUI-012 | Applies FUI-012. Markdown for user and assistant content. | Implemented | Automated | Documented | [the default renderer](../../../../src/markdown/defaultRenderer.test.tsx), and a real server that sends Markdown in [the core loop](../../../../src/integration/coreLoop.integration.test.tsx) |
| WUI-013 | Applies FUI-013. User, system, and assistant messages are visually distinct. | Implemented | Unverified | Documented | Manual check pending |
| WUI-014 | Applies FUI-014. Tool output is collapsed by default with a hint, and opens on request. | Implemented | Automated | Documented | [keeps tool output collapsed with a hint until the user opens it](../../../../src/app/messages/MessageBubble.test.tsx); [uses the first line of the tool output as the hint when the server gives no summary](../../../../src/app/messages/MessageBubble.test.tsx); [renders a tool result collapsed until the user opens it](../../../../src/integration/coreLoop.integration.test.tsx) |
| WUI-015 | Applies FUI-015. Assistant content is always shown; reasoning is a separate collapsed part that previews one line as `Reasoning: …`. | Implemented | Automated | Documented | [always shows assistant content and keeps reasoning collapsed until opened](../../../../src/app/messages/MessageBubble.test.tsx); [shows the reasoning of an in-progress reply as a collapsed block](../../../../src/app/messages/MessageBubble.test.tsx); [previews reasoning of several lines as one line](../../../../src/app/messages/MessageBubble.test.tsx) |
| WUI-033 | Applies FUI-033. Markdown for user and assistant content: paragraphs, emphasis, lists and task lists, quotations, headings, tables, links, inline code, and fenced code blocks with their language. | Implemented | Automated | Documented | [each construct of Markdown](../../../../src/markdown/defaultRenderer.test.tsx) |
| WUI-034 | Applies FUI-034. A message still arriving renders as it arrives, and settles once its Markdown is complete. | Implemented | Automated | Documented | [what is incomplete is closed while a message arrives](../../../../src/markdown/defaultRenderer.test.tsx), and [the step itself](../../../../src/markdown/streaming.test.ts) |
| WUI-035 | Applies FUI-035. Code blocks are highlighted by language, show the language, and can be copied. | Implemented | Automated | Documented | [the language, the highlight, and the copy](../../../../src/markdown/defaultRenderer.test.tsx) |
| WUI-036 | Applies FUI-036. LaTeX math renders, inline and in display blocks. | Implemented | Automated | Documented | [math, inline and in a display block](../../../../src/markdown/defaultRenderer.test.tsx) |
| WUI-037 | Applies FUI-037. Raw HTML in a message shows as text, and a link opens only when the user activates it. | Implemented | Automated | Documented | [raw HTML as text, and a link that opens only when the user acts](../../../../src/markdown/defaultRenderer.test.tsx); [the element of a link](../../../../src/markdown/parts/Link.test.tsx) |
| WUI-038 | Applies FUI-038. The user can switch a message between its rendered form and its source text. | Implemented | Automated | Documented | [the way to the source, and back](../../../../src/markdown/MessageBubble.markdown.test.tsx) |
| WUI-039 | Applies FUI-039. A file reference in a message opens where the host has an editor. In VS Code, see `WUI-313`. | Implemented | Automated | Documented | [what becomes a reference, and the element](../../../../../../vscode/crystal-lattice-vscode/src/webview/markdown.test.tsx); [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts); [the opening logic](../../../../../../vscode/crystal-lattice-vscode/test/unit/fileReference.test.ts) |

## Transcript

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-016 | Applies FUI-016. Messages are in order, newest last. | Implemented | Automated | Documented | [connects, lists the session it creates, and streams a reply into the transcript](../../../../src/integration/coreLoop.integration.test.tsx): the user's message precedes the reply |
| WUI-017 | Applies FUI-017. The transcript follows new content only at its bottom, and offers a return to the latest. | Implemented | Unverified | Documented | Manual check pending: needs real scrolling |
| WUI-018 | Applies FUI-018. The reply received so far is shown while it is produced. | Implemented | Automated | Documented | [connects, lists the session it creates, and streams a reply into the transcript](../../../../src/integration/coreLoop.integration.test.tsx); [shows the reasoning of an in-progress reply as a collapsed block](../../../../src/app/messages/MessageBubble.test.tsx); [marks the in-progress assistant row](../../../../src/app/messages/MessageBubble.test.tsx). No credential-free provider emits reasoning |
| WUI-019 | Applies FUI-019. A request is shown as active before any of its content has arrived. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-020 | Applies FUI-020. A failed request is reported with its error detail. | Implemented | Automated | Documented | [reports a failed request with its error detail](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-021 | Applies FUI-021. The transcript opens on the last fifty messages. A "Message limit" action opens a "Message range" dialog with Start and End; the range is kept per session while the UI runs. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript](../../../../src/app/CrystalLatticeApp.test.tsx): the default range `{ start: -50 }`; [applies a message range and keeps it for that session](../../../../src/app/CrystalLatticeApp.test.tsx); [rejects a message range that is not a number and changes nothing](../../../../src/app/CrystalLatticeApp.test.tsx); [connects, lists the session it creates, and streams a reply into the transcript](../../../../src/integration/coreLoop.integration.test.tsx): limiting to the newest message |

## Composer

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-022 | Applies FUI-022. Send appends the message and starts a request. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request](../../../../src/app/CrystalLatticeApp.test.tsx); [connects, lists the session it creates, and streams a reply into the transcript](../../../../src/integration/coreLoop.integration.test.tsx) |
| WUI-023 | Applies FUI-023. Append adds a message without a request; Resend starts a request without a message. | Implemented | Automated | Documented | [appends a message without starting a request](../../../../src/app/CrystalLatticeApp.test.tsx); [renders a tool result collapsed until the user opens it](../../../../src/integration/coreLoop.integration.test.tsx) (Resend) |
| WUI-024 | Applies FUI-024. The active request can be cancelled, and no second one starts meanwhile. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-025 | Applies FUI-025. The draft clears once its text was submitted. | Implemented | Automated | Documented | [appends a message without starting a request](../../../../src/app/CrystalLatticeApp.test.tsx); [connects, lists the session it creates, and streams a reply into the transcript](../../../../src/integration/coreLoop.integration.test.tsx) |

## Theme

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-026 | Applies FUI-026. The role and step names are the shared `Theme`'s. | Implemented | Automated | Documented | [declares the same color roles as the shared React Native theme](../../../../src/theme/theme.test.ts); [declares the same typography steps as the shared React Native theme](../../../../src/theme/theme.test.ts) |
| WUI-027 | Applies FUI-027. The default light values are the reference values. | Implemented | Automated | Documented | [uses the React Native default light values](../../../../src/theme/theme.test.ts); [declares every color role with the reference light value](../../../../src/theme/theme.test.ts); [declares every typography step with the reference font size and line height](../../../../src/theme/theme.test.ts) |
| WUI-040 | Applies FUI-040. Text comes from an open set of named roles, each with a size and a line height derived from the `ui` or the `content` base. New roles are added without changing components. | Implemented | Automated | Documented | [the table of roles](../../../../src/theme/typography.test.ts), and [the theme that carries them](../../../../src/theme/theme.test.ts) |
| WUI-041 | Applies FUI-041. Text follows the font size settings of the host where it has them. | Implemented | Automated | Documented | [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts), the first test, which changes a setting while the view is open; [the notice and the request](../../../../../../vscode/crystal-lattice-vscode/src/webview/hostSettings.test.ts) |
| WUI-042 | Applies FUI-042. Markdown headings follow a named heading scale, and a shell or a setting may choose a flatter one. | Implemented | Automated | Documented | [the two heading scales](../../../../src/theme/typography.test.ts), and [the scale a theme names](../../../../src/theme/ThemeContext.test.tsx). No setting of a shell exposes the choice yet |

## Nonfunctional requirements

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-028 | Applies FUI-028. The theme can be changed without changing components. | Implemented | Automated | Documented | [the default theme refers to the declared custom properties](../../../../src/theme/theme.test.ts) |
| WUI-029 | Applies FUI-029. Text is legible in the default theme. | Implemented | Human verified | Documented | Accepted as it is on the user's look of 2026-12-19; the two colors and the outlines of inputs were the user's judgment |
| WUI-030 | Applies FUI-030. Code blocks and a plain-text view use a fixed-width font. | Implemented | Automated | Documented | [the source of a message, in a fixed-width font](../../../../src/markdown/MessageBubble.markdown.test.tsx), and [a code block](../../../../src/markdown/defaultRenderer.test.tsx) |
| WUI-043 | Applies FUI-043. Markdown renders the same way in every shell. Which packages render it, and with what parameters, is each shell's choice. | Implemented | Automated | Documented | each shell states its renderer: [VS Code](../../../../../../vscode/crystal-lattice-vscode/src/webview/markdown.tsx), [Electron](../../../../../../desktop/crystal-lattice-desktop-electron/src/markdown.tsx); the same element and the same renderer options in each |
| WUI-044 | Applies FUI-044. A link can be shown, copied, and opened the ways the platform offers. Its text opens it the first way; hovering shows where it leads; the icon beside it shows the whole address, which one press selects, with a button for each way and for the copy; a right click offers the same. | Implemented | Automated | Documented | [the element of a link](../../../../src/markdown/parts/Link.test.tsx); [how VS Code composes it](../../../../../../vscode/crystal-lattice-vscode/src/webview/markdown.test.tsx); [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-045 | Applies FUI-045. An attempt to connect that gets no answer ends after ten seconds, with the reason; the connection in place, if any, stays. | Implemented | Automated | Documented | [an attempt that gets no answer, a stop, and a real socket that writes nothing](../../../../src/app/connection/useConnection.test.tsx) |
| WUI-046 | Applies FUI-045. While an attempt is in progress, the connection page offers "Stop", which ends the attempt; an answer that comes after it is ignored. | Implemented | Automated | Documented | [an attempt that gets no answer, a stop, and a real socket that writes nothing](../../../../src/app/connection/useConnection.test.tsx) |

## Web platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-101 | The built bundle can be served from any origin or path. | Implemented | Unverified | Documented | Real-browser run on 2026-12-13: served from `/web/` on a plain static server, the build mounts with no errors. A one-off run, not a retained test; your confirmation at checkpoint 4 |
| WUI-102 | Enter submits the message and Shift+Enter adds a line. | Implemented | Automated | Documented | [submits on Enter and keeps Shift+Enter for a new line](../../../../src/app/CrystalLatticeApp.test.tsx) |
| WUI-103 | A page that the server itself serves (`crystal-lattice --web`) connects to that server by itself; a page served from anywhere else asks for an address. | Implemented | Automated | Documented | [a started server serves the page and every file it references](../../../../../../application/python/tests/test_server_web_app.py), and [the page's choice of address](../../../../../../web/crystal-lattice-web/src/selfConnection.test.ts); a real-browser run on 2026-12-23: the page connected to its own server with no address typed |

## Electron platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-201 | The Electron application mounts the shared UI unchanged with the desktop layout. | Implemented | Automated | Documented | [completes the core loop, keeps the saved connection, and keeps its renderer away from the network](../../../../../../desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts) |
| WUI-202 | A web link opens in the system browser. | Implemented | Automated | Documented | [a web link opens through the application](../../../../../../desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts), with the call that would open the browser replaced in the application process for the run |
| WUI-203 | A saved connection is still there after the application is quit and opened again. | Implemented | Automated | Documented | [completes the core loop, keeps the saved connection, and keeps its renderer away from the network](../../../../../../desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts) |
| WUI-204 | The application connects to a server on the local network over plain HTTP. | Implemented | Automated | Documented | [connects to a server on the local network over plain HTTP](../../../../../../desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts); it runs where the machine has a local-network address and is skipped where it has none |
| WUI-205 | Page content reaches the network and the system only through what the application provides for it. | Implemented | Automated | Documented | [completes the core loop, keeps the saved connection, and keeps its renderer away from the network](../../../../../../desktop/crystal-lattice-desktop-electron/test/e2e/desktop.e2e.test.ts) |

## VS Code platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-301 | The VS Code shell uses the narrow layout with the important actions at the top. | Implemented | Automated | Documented | As `WUI-007`. The end-to-end test runs the core loop through the action bar in the real view: [completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-302 | The VS Code shell mounts the shared UI unchanged and completes the core loop against a real server. | Implemented | Automated | Documented | [completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts); its entry differs from the Web shell's by the adapters and the layout |
| WUI-303 | A request to a server is performed by the extension host. The page makes none. | Implemented | Automated | Documented | [performs a request to a server and returns its reply](../../../../../../vscode/crystal-lattice-vscode/test/unit/hostBridge.test.ts) and [stops a request when a cancel names it](../../../../../../vscode/crystal-lattice-vscode/test/unit/hostBridge.test.ts). The end-to-end test has the page try to reach the server by itself, and reads the policy's violation report |
| WUI-304 | The page loads only the extension's own files, under a policy that admits one script by its nonce. | Implemented | Automated | Documented | [admits one script, by its nonce, and nothing from the network](../../../../../../vscode/crystal-lattice-vscode/test/unit/webviewHtml.test.ts) and [reads the page's files from the manifest of the build](../../../../../../vscode/crystal-lattice-vscode/test/unit/webviewHtml.test.ts). The end-to-end test reads the policy and every reference of the live page |
| WUI-305 | The command "Crystal Lattice: Open" shows the view, and the extension activates on it. | Implemented | Automated | Documented | Each end-to-end test opens the view with that command, from the Command Palette: [completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-306 | A saved connection is still there after VS Code is quit and opened again. | Implemented | Automated | Documented | [completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) relaunches VS Code and finds it |
| WUI-307 | The shell connects to a server on the local network over plain HTTP. | Implemented | Automated | Documented | [connects to a server on the local network over plain HTTP](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts); it runs where the machine has a local-network address and is skipped where it has none |
| WUI-308 | The UI's colors follow the VS Code color theme. | Implemented | Human verified | Documented | Accepted as it is on the user's look of 2026-12-19; the colors were the user's judgment |
| WUI-309 | The extension can be packaged into a VSIX that installs into VS Code and runs the core loop. | Implemented | Automated | Documented | Both end-to-end tests pass against the VSIX installed into a temporary profile, with `CRYSTAL_LATTICE_E2E_PACKAGED=1`: [completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts) |
| WUI-310 | A web link opens outside VS Code, through VS Code. | Implemented | Automated | Documented | [the page asks the host to open it](../../../../../../vscode/crystal-lattice-vscode/src/webview/markdown.test.tsx); the browser itself is not opened by a test, by design, so that no test touches the machine |
| WUI-311 | A command opens the UI in an editor tab, which can be moved into a window of its own. | Implemented | Automated | Documented | [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts), the third test |
| WUI-312 | Applies FUI-041. Message text takes the editor's font size, and the other text takes `window.fontSize`. Both follow the settings while the view is open. Code, a message shown as plain text, and the Markdown source use the editor's font family; rendered Markdown uses the workbench's. | Implemented | Automated | Documented | [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts), the first test; [the settings as the host reads them](../../../../../../vscode/crystal-lattice-vscode/test/unit/hostSettings.test.ts) |
| WUI-313 | Applies FUI-039. A file reference opens in VS Code: a repository-relative path is resolved against the workspace, a position after the path places the cursor, and a file name in inline code opens when the file is found, or offers a choice. By default, only files inside the workspace open. | Implemented | Automated | Documented | [the end-to-end test in VS Code](../../../../../../vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts), the first test, with a path in prose, a name in backticks, a link, and an absolute path; [the opening logic](../../../../../../vscode/crystal-lattice-vscode/test/unit/fileReference.test.ts) |
