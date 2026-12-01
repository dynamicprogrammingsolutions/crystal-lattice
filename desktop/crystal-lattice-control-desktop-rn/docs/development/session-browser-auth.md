# Session browser authentication

Desktop browser authentication reuses the frontend SDK's
`SessionBrowserAuthController`. One provider at the desktop application root
owns at most one in-memory flow across open connections. `ChatPane` discovers
only fully validated `session_browser_auth` elements that explicitly declare
`presentation.macos.kind == "default_system_browser"` and only exposes them
when the native adapter is available.

Session notification follow-ups with `kind: "invoke_ui_element"` resolve an
exact current plugin/element/type match and call this same controller. A
stale, inapplicable, wrong-type, or unavailable reference cannot invoke the
provider start action directly.

The controller records the originating connection, session, plugin, element,
and provider attempt. Every status, cancellation, and callback operation uses
that identity. Closing the connection closes the native receiver immediately
and retains at most the matching cancellation until the same connection
returns or the attempt expires. Removing the saved connection, terminal
completion, cancellation, expiry, provider teardown, or application teardown
clears the receiver and private callback memory.

`MacOSSessionBrowserAuthNativeAdapter` bridges the shared contract to
`CrystalLatticeDesktopBrowserAuth`. The native module:

- binds only a declared port on `127.0.0.1` and advertises `localhost`;
- binds before the provider start action;
- opens `http` or `https` authorization URLs through `NSWorkspace`, which
  selects the user's default browser;
- accepts one bounded GET request for the exact path and localhost Host;
- returns a fixed no-store response without reflecting query data;
- stores the complete callback URL only in memory until one consume call;
- emits only an event kind and opaque flow ID to JavaScript;
- applies a 16 KiB header bound, 10-second accepted-request timeout, and
  15-minute receiver safety bound.

The native and React layers do not parse OAuth query fields. The public status
snapshot and UI contain only fixed messages and safe flow identity. There is
no persisted flow, callback, authorization URL, process-restoration record,
desktop credential store, embedded browser, or public relay.

Maintainer entry points:

- `src/browserAuth/DesktopSessionBrowserAuthContext.tsx`
- `src/browserAuth/macOSSessionBrowserAuthNativeAdapter.ts`
- `src/chat/ChatPane.tsx`
- `macos/CrystalLatticeControlDesktopRN-macOS/CrystalLatticeDesktopBrowserAuth.mm`

Focused verification:

```bash
npm test -- --runInBand --runTestsByPath \
  __tests__/macOSSessionBrowserAuthNativeAdapter.test.ts \
  __tests__/DesktopSessionBrowserAuth.test.tsx
npm run tsc
npm run test:macos-ui:browser-auth
```

The focused command builds into `build/browser-auth-derived-data` with the
dedicated
`com.dynamicprogrammingsolutions.crystallatticecontrol.macos.browserauthuitests`
bundle identifier. The installed or locally running Release application may
remain open while this harness runs.
