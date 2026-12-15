# Web UI requirements

Each row that references an `FUI-###` applies that portable requirement to the
web-based UI. Platform-specific requirements follow in their own sections. The
state vocabulary is defined in the [specification](index.md#state-vocabulary).

Evidence names tests in `packages/frontend-web-ui`. "Component" means
`src/**/*.test.tsx` under `vitest.config.ts`; "real backend" means
`src/integration/coreLoop.integration.test.tsx`, which runs the production UI
against a real server.

## Surfaces and navigation

| ID      | Requirement                                                                                                                                   | Implementation | Verification | Documentation | Evidence                                                                    |
| ------- | --------------------------------------------------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | --------------------------------------------------------------------------- |
| WUI-001 | Applies FUI-001. The shared UI renders the connection, sessions, and conversation views; the layout places them.                              | Implemented    | Automated    | Documented    | Component: the disconnected start shows all three                           |
| WUI-002 | Applies FUI-002. A row shows the session's presentation title, or its id, and its preview.                                                    | Implemented    | Automated    | Documented    | Component: session row content; real backend: the created session is listed |
| WUI-003 | Applies FUI-003. Selecting a row opens the conversation, and the open session's row is marked current.                                        | Implemented    | Automated    | Documented    | Component: selecting a row loads its transcript                             |
| WUI-004 | Applies FUI-004. A new session becomes the open conversation. Agent choice is not implemented: a new session uses the server's default agent. | In progress    | Unverified   | Documented    | Component covers the open-conversation part only                            |
| WUI-005 | Applies FUI-005. A window shows one conversation at a time.                                                                                   | Implemented    | Automated    | Documented    | Component: both layouts have one conversation slot                          |

## Layout model

| ID      | Requirement                                                                                                    | Implementation | Verification   | Documentation | Evidence                                                          |
| ------- | -------------------------------------------------------------------------------------------------------------- | -------------- | -------------- | ------------- | ----------------------------------------------------------------- |
| WUI-006 | Applies FUI-006. Views are built once and given to a layout as slots.                                          | Implemented    | Automated      | Documented    | Component: the same views render under a second, test-only layout |
| WUI-007 | Applies FUI-007. The host selects the layout through the `layout` property; the desktop layout is the default. | Implemented    | Automated      | Documented    | Component: layout selection                                       |
| WUI-008 | Applies FUI-008. A narrow layout with the important actions at the top, for the VS Code shell.                 | Not started    | Unverified     | Documented    | Planned in the VS Code subtask                                    |
| WUI-009 | Applies FUI-009. The desktop layout shows the session list and the conversation at the same time.              | Implemented    | Human verified | Documented    | First-look checkpoint, 2026-12-13                                 |

## Connection

| ID      | Requirement                                                                                                                                             | Implementation | Verification | Documentation | Evidence                                                                            |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ----------------------------------------------------------------------------------- |
| WUI-010 | Applies FUI-010. Uses the shared SDK's connection records and store, and defines no connection semantics.                                               | Implemented    | Automated    | Documented    | Component: connection tests                                                         |
| WUI-011 | Applies FUI-011. A candidate connection is validated with `listAgents()` before it replaces the current one; a failure reports why and changes nothing. | Implemented    | Automated    | Documented    | Component: failed connection keeps the current one; invalid port contacts no server |
| WUI-012 | Applies FUI-012. Saved connections are listed, and a connection made before the saved ones finish loading is kept.                                      | Implemented    | Automated    | Documented    | Component: saved connection offered again; connection before load completes         |
| WUI-013 | Applies FUI-013. A direct connection is a host and a port, reached at `http://<host>:<port>`.                                                           | Implemented    | Automated    | Documented    | Real backend: connects to the started server by host and port                       |

## Message rendering

| ID      | Requirement                                                                                          | Implementation | Verification | Documentation | Evidence                                                                                                                                                                     |
| ------- | ---------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WUI-014 | Applies FUI-014. One dispatcher selects a renderer by role; an unknown role still shows its content. | Implemented    | Automated    | Documented    | Component: system and unknown roles                                                                                                                                          |
| WUI-015 | Applies FUI-015. Display text comes from the shared SDK's `selectDisplayContent`.                    | Implemented    | Automated    | Documented    | Component: display text preferred over raw content                                                                                                                           |
| WUI-016 | Applies FUI-016. Message text is monospace and wraps naturally.                                      | Implemented    | Unverified   | Documented    | Styling; awaits visual confirmation                                                                                                                                          |
| WUI-017 | Applies FUI-017. Markdown for user and assistant content.                                            | Not started    | Unverified   | Documented    | Deferred by decision on 2026-12-13: plain text first                                                                                                                         |
| WUI-018 | Applies FUI-018. The user message is a compact bubble.                                               | Implemented    | Unverified   | Documented    | Styling; awaits visual confirmation                                                                                                                                          |
| WUI-019 | Applies FUI-019. The system message has a border and a smaller italic font.                          | Implemented    | Unverified   | Documented    | Styling; awaits visual confirmation                                                                                                                                          |
| WUI-020 | Applies FUI-020. Tool output is collapsed by default with a hint, and height-limited when expanded.  | Implemented    | Automated    | Documented    | Component: collapsed, hint, expanded; real backend: a real tool result is collapsed until opened                                                                             |
| WUI-021 | Applies FUI-021. Assistant content is always shown; reasoning is a separate collapsed block.         | Implemented    | Automated    | Documented    | Component: content shown, reasoning collapsed then opened, also for an in-progress reply. No credential-free provider emits reasoning, so a real server does not exercise it |

## Transcript

| ID      | Requirement                                                                                                      | Implementation | Verification | Documentation | Evidence                                                                                                   |
| ------- | ---------------------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ---------------------------------------------------------------------------------------------------------- |
| WUI-022 | Applies FUI-022. Messages are in order, newest at the bottom.                                                    | Implemented    | Unverified   | Documented    | Real backend asserts the order `user`, then `assistant`; scroll position itself awaits visual confirmation |
| WUI-023 | Applies FUI-023. The transcript follows new content only while at the bottom, and offers a return to the latest. | Implemented    | Unverified   | Documented    | Requires layout; awaits visual confirmation                                                                |
| WUI-024 | Applies FUI-024. The in-progress row shows the reply text received so far.                                       | Implemented    | Automated    | Documented    | Real backend: the in-progress row is observed before the reply is a message                                |
| WUI-025 | Applies FUI-025. A request is shown as active before any of its content has arrived.                             | Implemented    | Automated    | Documented    | Component: the request indicator appears after sending                                                     |
| WUI-026 | Applies FUI-026. A failed request is reported with its error detail.                                             | Implemented    | Unverified   | Documented    | No test produces a request error                                                                           |
| WUI-027 | Applies FUI-027. The transcript opens on the last fifty messages.                                                | Implemented    | Automated    | Documented    | Component: messages are requested with the range `{ start: -50 }`                                          |

## Composer

| ID      | Requirement                                                                                          | Implementation | Verification | Documentation | Evidence                                                                     |
| ------- | ---------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ---------------------------------------------------------------------------- |
| WUI-028 | Applies FUI-028. Send appends the message and starts a request.                                      | Implemented    | Automated    | Documented    | Component: the backend receives the message; real backend: the reply arrives |
| WUI-029 | Applies FUI-029. Append adds a message without a request; Resend starts a request without a message. | Implemented    | Unverified   | Documented    | Only Resend is exercised, by the real-backend tool result                    |
| WUI-030 | Applies FUI-030. Cancel cancels the active request. This UI uses a hard cancel.                      | Implemented    | Automated    | Documented    | Component: `cancelRequest` receives the active request id                    |
| WUI-031 | Applies FUI-031. No second request starts while one is active.                                       | Implemented    | Automated    | Documented    | Component: Send is disabled while a request is active                        |
| WUI-032 | Applies FUI-032. Each submission carries an idempotency key.                                         | Implemented    | Automated    | Documented    | Component: the key is sent with the message                                  |
| WUI-033 | Applies FUI-033. The draft clears once its text was submitted.                                       | Implemented    | Automated    | Documented    | Real backend: the draft is empty after the reply                             |

## Theme tokens

| ID      | Requirement                                                                                                   | Implementation | Verification | Documentation | Evidence                                                                                                                        |
| ------- | ------------------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| WUI-034 | Applies FUI-034. Components read colors and text sizes through theme roles, exposed as CSS custom properties. | Implemented    | Automated    | Documented    | `src/theme/theme.test.ts`: the default theme refers to the declared properties                                                  |
| WUI-035 | Applies FUI-035. The role and step names are the shared `Theme`'s.                                            | Implemented    | Unverified   | Documented    | The names were transcribed; no test compares them with the React Native declaration                                             |
| WUI-036 | Applies FUI-036. The default light values are the reference values.                                           | Implemented    | Unverified   | Documented    | `tokens.css` matches the transcribed reference values (`src/theme/theme.test.ts`); the transcription itself awaits confirmation |

## Test identifiers

| ID      | Requirement                                                                                                         | Implementation | Verification | Documentation | Evidence                                                                        |
| ------- | ------------------------------------------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ------------------------------------------------------------------------------- |
| WUI-037 | Applies FUI-037. Rows, triggers, and controls carry `data-testid` values derived from entity or action identifiers. | Implemented    | Automated    | Documented    | Every component and real-backend test selects production elements by identifier |

## Web platform

| ID      | Requirement                                                                       | Implementation | Verification   | Documentation | Evidence                                                                            |
| ------- | --------------------------------------------------------------------------------- | -------------- | -------------- | ------------- | ----------------------------------------------------------------------------------- |
| WUI-101 | The built bundle can be served from any origin or path.                           | Implemented    | Unverified     | Documented    | The production build mounts; serving from a subpath is a manual check at completion |
| WUI-102 | In development, the dev server proxies the SDK's API path prefixes to the server. | Implemented    | Human verified | Documented    | Real-browser runs on 2026-12-13, including the first-look checkpoint                |
| WUI-103 | In development, the connect form starts at the page's own address.                | Implemented    | Automated      | Documented    | Component: the host-provided default address                                        |
| WUI-104 | Enter submits the message and Shift+Enter adds a line.                            | Implemented    | Unverified     | Documented    | Awaiting a keyboard check                                                           |

## Electron platform

| ID      | Requirement                                                                | Implementation | Verification | Documentation | Evidence                        |
| ------- | -------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ------------------------------- |
| WUI-201 | The Electron shell mounts the shared UI unchanged with the desktop layout. | Not started    | Unverified   | Documented    | Planned in the Electron subtask |

## VS Code platform

| ID      | Requirement                                                                     | Implementation | Verification | Documentation | Evidence                       |
| ------- | ------------------------------------------------------------------------------- | -------------- | ------------ | ------------- | ------------------------------ |
| WUI-301 | The VS Code shell uses the narrow layout with the important actions at the top. | Not started    | Unverified   | Documented    | Planned in the VS Code subtask |
