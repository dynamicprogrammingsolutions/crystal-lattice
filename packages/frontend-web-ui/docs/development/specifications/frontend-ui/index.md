# Web UI specification

Status: The walking skeleton is implemented on the Web shell. Markdown, agent
choice for new sessions, the narrow layout, and the Electron and VS Code shells
are not implemented.

This specification records how the portable frontend UI requirements apply to
the web-based UI: the shared package `@crystal-lattice/frontend-web-ui` and the
shells that mount it. The portable requirements are at
`docs/development/specifications/frontend-ui/` and are referenced here by their
`FUI-###` identifiers.

- [Requirements and evidence](requirements.md): each applied portable
  requirement and each platform-specific requirement, with completion state
- [Technical specification](technical-spec.md): the technical contract of the
  package and its shells

## Layers

This specification has three layers:

1. **Application of the portable requirements.** Each `WUI-###` row that
   references an `FUI-###` states how that requirement applies here.
2. **Technical details.** The technical specification describes the current
   implementation.
3. **Platform-specific requirements.** One section per platform, kept inside
   this specification. A section becomes its own page when it grows large, and
   a platform specification can later be split out.

## How the portable requirements apply

| Group                   | How it applies to the web-based UI                                                                                                                                  |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Surfaces and navigation | The three surfaces are views in the package. The desktop layout shows them all at once, so selecting a session does not navigate away from the list.                |
| Layout model            | A host passes a layout component to `CrystalLatticeApp`. The Web shell uses the default desktop layout.                                                             |
| Connection              | The connection view, the saved-connection list, and the validation-before-replacement rule are implemented in the package over the shared SDK's connection records. |
| Message rendering       | One dispatcher with a renderer per role. Content is plain text in this version; Markdown is deferred.                                                               |
| Transcript              | Native scrolling with bottom following, an in-progress row, and a request indicator.                                                                                |
| Composer                | Send, Append, Resend, and Cancel.                                                                                                                                   |
| Theme tokens            | CSS custom properties that carry the shared theme roles, read through a React context.                                                                              |
| Test identifiers        | Every row, trigger, and control has a `data-testid` derived from its entity or action identifier.                                                                   |

## Shells

| Shell    | Location                                             | Layout  | State                 |
| -------- | ---------------------------------------------------- | ------- | --------------------- |
| Web      | `web/crystal-lattice-web`                            | Desktop | Core loop implemented |
| Electron | `desktop/crystal-lattice-desktop-electron` (planned) | Desktop | Not started           |
| VS Code  | `vscode/crystal-lattice-vscode` (planned)            | Narrow  | Not started           |

## Platform-specific requirements

### Web platform

- The built bundle is static and uses a relative base, so it can be served from
  any origin or path.
- The server sends no CORS headers, so in development the dev server proxies
  the SDK's API path prefixes to the server. The connect form then starts at
  the page's own address.
- Enter submits the message and Shift+Enter adds a line.

### Electron platform

- The Electron shell mounts the shared UI unchanged with the desktop layout and
  supplies the host's storage, link opening, and direct backend.

### VS Code platform

- The VS Code shell uses the narrow layout, with the important actions at the
  top, because a side panel has no room for a sidebar beside the conversation.

## State vocabulary

| Column         | Values                                                             |
| -------------- | ------------------------------------------------------------------ |
| Implementation | `Not started`, `In progress`, `Implemented`, `Deferred`, `Removed` |
| Verification   | `Unverified`, `Automated`, `Human verified`, `Not applicable`      |
| Documentation  | `Pending`, `Documented`, `Not applicable`                          |

A state describes the complete requirement. Partial evidence is recorded in the
evidence column without promoting an incompletely covered requirement.

## Related documentation

- Portable requirements: `docs/development/specifications/frontend-ui/`
- Connection model: `docs/development/specifications/frontend-connection-lifecycle/`
- History ranges and message navigation: `docs/development/specifications/chat-transcript-navigation/`
