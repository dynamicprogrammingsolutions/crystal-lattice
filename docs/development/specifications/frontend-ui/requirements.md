# Frontend UI requirements

These are the portable requirements of a Crystal Lattice UI. They carry no
completion state, because several frontends may implement them. Each UI
records how it applies them, and its own completion, in its own specification.

## Surfaces and navigation

| ID | Requirement |
| --- | --- |
| FUI-001 | A UI provides three surfaces: connection, where the user reaches a server; sessions, listing the sessions of the active connection; and conversation, showing one open conversation. |
| FUI-002 | Each session row shows the session's title and a preview of its latest content. |
| FUI-003 | Selecting a session opens its conversation, and the user can tell which conversation is open. |
| FUI-004 | Creating a session makes the new session the open conversation. When the server offers more than one agent, the user can choose the agent for the new session. |
| FUI-005 | A window shows one conversation at a time. |

## Layout model

| ID | Requirement |
| --- | --- |
| FUI-006 | Views are built independently of how a layout arranges them, and every layout presents the same views. |
| FUI-007 | The host selects the layout for its window. |
| FUI-008 | A layout decides where each view goes and where the important actions sit. A layout for a narrow host places the important actions at the top. |
| FUI-009 | A layout for a wide window shows the session list and the conversation at the same time. |

## Connection

| ID | Requirement |
| --- | --- |
| FUI-010 | A UI connects through the connection model of the frontend connection lifecycle specification, and defines no connection semantics of its own. |
| FUI-011 | A new connection is validated before it replaces the current one. A failed attempt leaves the user connected to the previous server and reports why it failed. |
| FUI-012 | A UI lists saved connections and lets the user reconnect to one of them. |
| FUI-013 | A direct connection is identified by a host and a port, and reaches the server at `http://<host>:<port>`. |

## Message rendering

| ID | Requirement |
| --- | --- |
| FUI-014 | Each message is rendered by a renderer chosen for its role. A role without its own renderer still shows its content. |
| FUI-015 | The displayed text is the server's display content when the message carries one, and otherwise the message's raw content. |
| FUI-016 | Message text uses a fixed-width font and wraps naturally. |
| FUI-017 | User and assistant content is rendered as Markdown. The other roles are rendered as plain text. |
| FUI-018 | A user message is rendered as a compact bubble. |
| FUI-019 | A system message is rendered with a border, in a smaller italic font. |
| FUI-020 | Tool output is a block that is collapsed by default and shows a short hint. When expanded, it is height-limited and scrolls inside. |
| FUI-021 | An assistant message always shows its final content. Its reasoning, when present, is a separate block that is collapsed by default and height-limited when expanded. |

## Transcript

| ID | Requirement |
| --- | --- |
| FUI-022 | The transcript shows messages in order, newest at the bottom. |
| FUI-023 | The transcript follows new content only while the user is at its bottom. Scrolling away stops the following, and the user can return to the latest content. |
| FUI-024 | While a reply is being produced, the text and reasoning received so far are shown as an in-progress assistant row after the last message. |
| FUI-025 | The transcript shows that a request is active before any of its content has arrived. |
| FUI-026 | A failed request is reported to the user with its error detail. |
| FUI-027 | The transcript opens on the most recent messages. The default window is the last fifty messages; history ranges are specified by the chat transcript navigation specification. |

## Composer

| ID | Requirement |
| --- | --- |
| FUI-028 | Submitting from the composer appends the message to the session and starts a request. |
| FUI-029 | The user can append a message without starting a request, and can start a request on the existing history without appending a message. |
| FUI-030 | The user can cancel the active request. |
| FUI-031 | While a request is active, the composer does not start another. |
| FUI-032 | Each submission carries an idempotency key. |
| FUI-033 | The draft clears once its text was submitted. |

## Theme tokens

| ID | Requirement |
| --- | --- |
| FUI-034 | A UI reads every color and text size through theme roles, not through raw values. |
| FUI-035 | The color roles and the typography steps are the same in every frontend. |
| FUI-036 | The default light theme uses the reference values. |

## Test identifiers

| ID | Requirement |
| --- | --- |
| FUI-037 | Production rows, action triggers, and dialog controls carry stable test identifiers that are based on entity or action identifiers. Tests select them; no test-only copies of the UI exist. |
