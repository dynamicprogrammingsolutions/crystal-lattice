# Frontend UI requirements

These are the portable requirements of a Crystal Lattice UI: what a user can
expect of it, whichever frontend they use. They carry no completion state,
because several frontends may implement them. Each UI records how it applies
them, and its own completion, in its own specification.

A requirement states an expectation a user can check, not how it is met.
Colors, fonts, and spacing are left to each frontend, except where the choice
is itself the expectation, as with code blocks.

The set is a first version. Each view still needs its own pass against the
reference implementations to replace first-draft wording with the real rules.

## Surfaces and navigation

| ID | Requirement |
| --- | --- |
| FUI-001 | A UI provides three surfaces: connection, where the user reaches a server; sessions, listing the sessions of the active connection; and conversation, showing one open conversation. |
| FUI-002 | Each session row shows the session's title and a preview of its latest content. |
| FUI-003 | Selecting a session opens its conversation, and the user can tell which conversation is open. |
| FUI-004 | Creating a session makes the new session the open conversation. |
| FUI-005 | When the server offers more than one agent, the user can choose the agent for a new session. |

## Layout model

| ID | Requirement |
| --- | --- |
| FUI-006 | A layout for a wide window shows the session list and the conversation at the same time. |
| FUI-007 | A layout for a narrow window keeps the important actions at the top, within reach. |

## Connection

Connection behavior is specified by the frontend connection lifecycle
specification. These are the parts every UI shows.

| ID | Requirement |
| --- | --- |
| FUI-008 | A new connection is validated before it replaces the current one. A failed attempt leaves the user connected to the previous server and reports why it failed. |
| FUI-009 | A UI lists saved connections and lets the user reopen one. A direct connection is identified by a host and a port. |

## Message rendering

| ID | Requirement |
| --- | --- |
| FUI-010 | A message of any role shows its content. |
| FUI-011 | The displayed text is the server's display content when the message carries one, and otherwise the message's raw content. |
| FUI-012 | User and assistant content is rendered as Markdown. |
| FUI-013 | User, system, and assistant messages are visually distinct from each other. |
| FUI-014 | Tool output is collapsed by default and shows a short hint. The user can open it. |
| FUI-015 | An assistant message always shows its final content. Its reasoning, when present, is a separate part that is collapsed by default, shows a one-line preview, and can be opened. |

## Transcript

| ID | Requirement |
| --- | --- |
| FUI-016 | The transcript shows messages in their order, with the newest last. |
| FUI-017 | The transcript follows new content only while the user is at its bottom, and lets the user return to the latest content. |
| FUI-018 | While a reply is being produced, the text and reasoning received so far are shown. |
| FUI-019 | The transcript shows that a request is active before any of its content has arrived. |
| FUI-020 | A failed request is reported to the user with its error detail. |
| FUI-021 | The transcript opens on the most recent messages. The default window is the last fifty messages, and the user can set the start and the end of the loaded range. History ranges are specified by the chat transcript navigation specification. |

## Composer

| ID | Requirement |
| --- | --- |
| FUI-022 | Submitting from the composer appends the message to the session and starts a request. |
| FUI-023 | The user can append a message without starting a request, and can start a request on the existing history without appending a message. |
| FUI-024 | While a request is active, the user can cancel it, and cannot start another. |
| FUI-025 | The draft clears once its text was submitted. |

## Theme

| ID | Requirement |
| --- | --- |
| FUI-026 | The theme roles are the same in every frontend. |
| FUI-027 | The default light theme uses the reference values. |

## Nonfunctional requirements

These state qualities a user can expect. How a frontend achieves them is its
own choice.

| ID | Requirement |
| --- | --- |
| FUI-028 | Colors and typography can be changed through the theme without changing components. |
| FUI-029 | Text is legible in the default theme: it has enough contrast with its background, and it wraps instead of running off the screen. |
| FUI-030 | Code blocks, and a plain-text view of message content, use a fixed-width font. |
