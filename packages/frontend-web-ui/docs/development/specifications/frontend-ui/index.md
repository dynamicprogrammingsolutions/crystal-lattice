# Web UI specification

Status: The walking skeleton is implemented on the Web, Electron, and VS
Code shells, with agent choice for new sessions, a user-set message range,
and the narrow layout. Markdown is not implemented. Whether the colors that
follow the VS Code theme are good enough waits for a first look.

After a first look at the VS Code shell, adjustments are decided and not
implemented: pages instead of dialogs in the narrow layout, popovers for the
message range and the agent choice, text roles that follow the host's font
sizes, an editor tab in VS Code, and Markdown. Their rows are marked `Not
started`.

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
   implementation, including choices that are not requirements: the
   development proxy, the prefilled connect form, idempotency keys, test
   identifiers, fonts, and spacing.
3. **Platform-specific requirements.** One section per platform, kept inside
   this specification. A section becomes its own page when it grows large, and
   a platform specification can later be split out.

## How the portable requirements apply

| Group | How it applies to the web-based UI |
| --- | --- |
| Surfaces and navigation | The three surfaces are views in the package. The desktop layout shows them all at once, so selecting a session does not navigate away from the list. "New session" asks for the agent when the server offers more than one. |
| Layout model | A host passes a layout component to `CrystalLatticeApp`. The Web and Electron shells use the default desktop layout. The VS Code shell uses the narrow layout: an action bar above the conversation, and the session list and the connection view in dialogs over it. |
| Connection | The connection view, the saved-connection list, and the validation-before-replacement rule are implemented in the package over the shared SDK's connection records. |
| Message rendering | One dispatcher with a renderer per role. Content is plain text in this version; Markdown is deferred. |
| Transcript | Native scrolling with bottom following, an in-progress row, and a request indicator. |
| Composer | Send, Append, Resend, and Cancel. Enter submits and Shift+Enter adds a line. |
| Theme | CSS custom properties that carry the shared theme roles, read through a React context. |
| Nonfunctional | The theme is overridable through those custom properties. Legibility of secondary text is an open point, recorded in its requirement row. |

## Shells

| Shell | Location | Layout | State |
| --- | --- | --- | --- |
| Web | `web/crystal-lattice-web` | Desktop | Core loop implemented |
| Electron | `desktop/crystal-lattice-desktop-electron` | Desktop | Core loop implemented; an unsigned macOS build |
| VS Code | `vscode/crystal-lattice-vscode` | Narrow | Core loop implemented; an unsigned VSIX; adjustments after the first look are decided and not implemented; the theme mapping awaits its judgment |

## Platform-specific requirements

### Web platform

- The built bundle is static and uses a relative base, so it can be served from
  any origin or path.
- Enter submits the message and Shift+Enter adds a line.

### Electron platform

- The Electron application mounts the shared UI unchanged with the desktop
  layout, and supplies the host's storage, link opening, and direct backend.
- Page content reaches the network and the system only through what the
  application provides for it. The renderer makes no request of its own.
- Saved connections outlive the application.

### VS Code platform

- The VS Code shell uses the narrow layout, with the important actions at the
  top, because a side panel has no room for a sidebar beside the conversation.
- The VS Code shell mounts the shared UI unchanged, and supplies the host's
  storage, link opening, and direct backend.
- The page makes no request of its own. The extension host performs every
  request, after reading and checking it.
- Saved connections live in the extension's state and outlive VS Code.
- The UI's colors follow the VS Code color theme.
- Decided, not implemented: pages instead of dialogs, text sizes from the
  editor's font size and `window.fontSize`, an editor tab, and file
  references that open (`WUI-311` to `WUI-313`).

## State vocabulary

| Column | Values |
| --- | --- |
| Implementation | `Not started`, `In progress`, `Implemented`, `Deferred`, `Removed` |
| Verification | `Unverified`, `Automated`, `Human verified`, `Not applicable` |
| Documentation | `Pending`, `Documented`, `Not applicable` |

## Related documentation

- Portable requirements: `docs/development/specifications/frontend-ui/`
- Connection model: `docs/development/specifications/frontend-connection-lifecycle/`
- History ranges and message navigation: `docs/development/specifications/chat-transcript-navigation/`
