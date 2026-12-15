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
| WUI-001 | Applies FUI-001. The shared UI renders the connection, sessions, and conversation views; the layout places them. | Implemented | Automated | Documented | [starts disconnected with the shared default address][app] |
| WUI-002 | Applies FUI-002. A row shows the session's presentation title, or its id, and its preview. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript][app] |
| WUI-003 | Applies FUI-003. Selecting a row opens the conversation, and the open session's row is marked current. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript][app] |
| WUI-004 | Applies FUI-004. A new session becomes the open conversation. | Implemented | Automated | Documented | [creates a session through the backend and selects it][app] |
| WUI-005 | Applies FUI-005. With one agent the session is created with it; with more, "New session" opens a picker and the session is created with the chosen agent. | Implemented | Automated | Documented | [creates the session directly when the server offers one agent][app]; [lets the user choose the agent when the server offers more than one][app]; [creates nothing when the agent picker is cancelled][app]; [offers the agents of the new connection, not those of the previous one][app] |

## Layout model

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-006 | Applies FUI-006. The desktop layout shows the session list and the conversation at the same time. | Implemented | Human verified | Documented | First-look checkpoint, 2026-12-13 |
| WUI-007 | Applies FUI-007. A narrow layout with the important actions at the top, for the VS Code shell. | Not started | Unverified | Documented | Planned with the VS Code shell |

## Connection

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-008 | Applies FUI-008. A candidate connection is validated before it replaces the current one; a failure reports why and changes nothing. | Implemented | Automated | Documented | [keeps the current connection when a new one fails, and shows why][app]; [rejects an invalid port before contacting any server][app]; [stays connected when a connection is made before saved connections finish loading][app] |
| WUI-009 | Applies FUI-009. Saved connections are listed and reopen; a direct connection is a host and a port. | Implemented | Automated | Documented | [saves the connection and offers it again on the next start][app] |

## Message rendering

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-010 | Applies FUI-010. A message of any role shows its content. | Implemented | Automated | Documented | [renders a system message and an unknown role without dropping content][bubble] |
| WUI-011 | Applies FUI-011. Display text comes from the shared SDK's `selectDisplayContent`. | Implemented | Automated | Documented | [prefers the server display text over the raw content][bubble] |
| WUI-012 | Applies FUI-012. Markdown for user and assistant content. | Not started | Unverified | Documented | Deferred by decision on 2026-12-13: plain text first |
| WUI-013 | Applies FUI-013. User, system, and assistant messages are visually distinct. | Implemented | Unverified | Documented | Manual check pending |
| WUI-014 | Applies FUI-014. Tool output is collapsed by default with a hint, and opens on request. | Implemented | Automated | Documented | [keeps tool output collapsed with a hint until the user opens it][bubble]; [uses the first line of the tool output as the hint when the server gives no summary][bubble]; [renders a tool result collapsed until the user opens it][integration] |
| WUI-015 | Applies FUI-015. Assistant content is always shown; reasoning is a separate collapsed part. | Implemented | Automated | Documented | [always shows assistant content and keeps reasoning collapsed until opened][bubble]; [shows the reasoning of an in-progress reply as a collapsed block][bubble] |

## Transcript

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-016 | Applies FUI-016. Messages are in order, newest last. | Implemented | Automated | Documented | [connects, lists the session it creates, and streams a reply into the transcript][integration]: the user's message precedes the reply |
| WUI-017 | Applies FUI-017. The transcript follows new content only at its bottom, and offers a return to the latest. | Implemented | Unverified | Documented | Manual check pending: needs real scrolling |
| WUI-018 | Applies FUI-018. The reply received so far is shown while it is produced. | Implemented | Automated | Documented | [connects, lists the session it creates, and streams a reply into the transcript][integration]; [shows the reasoning of an in-progress reply as a collapsed block][bubble]; [marks the in-progress assistant row][bubble]. No credential-free provider emits reasoning |
| WUI-019 | Applies FUI-019. A request is shown as active before any of its content has arrived. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request][app] |
| WUI-020 | Applies FUI-020. A failed request is reported with its error detail. | Implemented | Automated | Documented | [reports a failed request with its error detail][app] |
| WUI-021 | Applies FUI-021. The transcript opens on the last fifty messages. A "Message limit" action opens a "Message range" dialog with Start and End; the range is kept per session while the UI runs. | Implemented | Automated | Documented | [connects, lists sessions, and shows a session transcript][app]: the default range `{ start: -50 }`; [applies a message range and keeps it for that session][app]; [rejects a message range that is not a number and changes nothing][app]; [connects, lists the session it creates, and streams a reply into the transcript][integration]: limiting to the newest message |

## Composer

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-022 | Applies FUI-022. Send appends the message and starts a request. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request][app]; [connects, lists the session it creates, and streams a reply into the transcript][integration] |
| WUI-023 | Applies FUI-023. Append adds a message without a request; Resend starts a request without a message. | Implemented | Automated | Documented | [appends a message without starting a request][app]; [renders a tool result collapsed until the user opens it][integration] (Resend) |
| WUI-024 | Applies FUI-024. The active request can be cancelled, and no second one starts meanwhile. | Implemented | Automated | Documented | [sends with an idempotency key, then cancels the active request][app] |
| WUI-025 | Applies FUI-025. The draft clears once its text was submitted. | Implemented | Automated | Documented | [appends a message without starting a request][app]; [connects, lists the session it creates, and streams a reply into the transcript][integration] |

## Theme

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-026 | Applies FUI-026. The role and step names are the shared `Theme`'s. | Implemented | Automated | Documented | [declares the same color roles as the shared React Native theme][theme]; [declares the same typography steps as the shared React Native theme][theme] |
| WUI-027 | Applies FUI-027. The default light values are the reference values. | Implemented | Automated | Documented | [uses the React Native default light values][theme]; [declares every color role with the reference light value][theme]; [declares every typography step with the reference font size and line height][theme] |

## Nonfunctional requirements

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-028 | Applies FUI-028. The theme can be changed without changing components. | Implemented | Automated | Documented | [the default theme refers to the declared custom properties][theme] |
| WUI-029 | Applies FUI-029. Text is legible in the default theme. | In progress | Unverified | Documented | Text wraps. Contrast needs a decision: secondary text uses the reference `#8E8E93` on `#F2F2F7`, about 2.9:1, where WCAG AA asks 4.5:1 for normal text |
| WUI-030 | Applies FUI-030. Code blocks and a plain-text view use a fixed-width font. | In progress | Unverified | Documented | All message text is fixed-width today; code blocks arrive with Markdown, and there is no plain-text toggle yet |

## Web platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-101 | The built bundle can be served from any origin or path. | Implemented | Unverified | Documented | Manual check at completion: serve the build from a subpath |
| WUI-102 | Enter submits the message and Shift+Enter adds a line. | Implemented | Automated | Documented | [submits on Enter and keeps Shift+Enter for a new line][app] |

## Electron platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-201 | The Electron shell mounts the shared UI unchanged with the desktop layout. | Not started | Unverified | Documented | Planned with the Electron shell |

## VS Code platform

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| WUI-301 | The VS Code shell uses the narrow layout with the important actions at the top. | Not started | Unverified | Documented | Planned with the VS Code shell |

[app]: ../../../../src/app/CrystalLatticeApp.test.tsx
[bubble]: ../../../../src/app/messages/MessageBubble.test.tsx
[theme]: ../../../../src/theme/theme.test.ts
[integration]: ../../../../src/integration/coreLoop.integration.test.tsx
