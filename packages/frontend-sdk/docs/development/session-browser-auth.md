# Session browser-auth orchestration

The frontend SDK implements the host-neutral orchestration for validated
`session_browser_auth` UI elements. It does not implement a browser or a
localhost listener.

Maintainer entry points:

- `src/plugins/sessionBrowserAuth.ts`
- `src/plugins/sessionBrowserAuthController.ts`
- `src/backend/restBackend.ts`

`normalizeSessionBrowserAuthElements(...)` validates the complete declaration,
all start/status/cancel application-action bindings, and the referenced
applicable `session_action_callback`. Ordinary session-action selectors do not
include this UI type.

Notification and direct displays may reference an applicable declaration with
`kind: "invoke_ui_element"`, `plugin`, `element_id`, and `ui_type`.
`resolveInvokedSessionBrowserAuthElement(...)` accepts only one exact
`session_browser_auth` match from the already normalized current-session
elements. Hosts pass that element to the same controller used by ordinary
session action rows; they do not derive or invoke `start.action_id` from the
follow-up.

For Desktop server login, `application_browser_auth` declares a connection-owned
start, status, cancel and callback. Its `callback` names an application `plugin`
and `action_id` accepting `login_id` and `redirect_url`. The Sessions action's
`browser_auth_element_id` and the banner's `invoke_ui_element` reference the
same declaration. `resolveApplicationBrowserAuthElement` validates it against
the owning connection's current schema and action definitions. The controller
starts with `sessionId: null` and uses application actions for the entire
attempt, including reconnect reconciliation.

`SessionBrowserAuthController` owns at most one in-memory flow. It:

1. asks an injected native adapter to bind the declared receiver;
2. validates the returned localhost URI;
3. starts the action for the exact connection and session;
4. passes the authorization URL directly to the adapter;
5. polls with the declared attempt ID and terminal states;
6. consumes one opaque callback URL from the adapter;
7. invokes `executeSessionActionCallback(...)` for the declared callback
   element and exact named connection/session;
8. closes the adapter and retires callback memory on every terminal outcome.

The public snapshot contains only safe flow identity, state, expiry, fixed
messages, and fixed error codes. Authorization URLs and callback URLs are
never included. The authorization URL remains a local variable only until
presentation. An accepted callback may remain in one private in-memory slot
while the exact connection is unavailable, never beyond the provider-declared
expiry.

After an uncertain callback transport result, reconnect first queries status.
It retries the callback only if the attempt is still pending. Another
connection is never substituted, and the controller requests no navigation or
focus changes.

Callback consumption, forwarding, and reconnect reconciliation are serialized
per flow. Duplicate native callback-ready events and repeated connection
availability notifications are coalesced while callback work is in flight.
This is required because a provider callback is one-shot: concurrent forwarding
could let one request claim the callback while another observes the still
pending attempt and incorrectly cancels it.

Cancellation closes local resources immediately. If the named backend is
unavailable, one attempt-scoped cancel remains in memory and is sent once when
that connection returns before expiry. Removing the named connection cancels
the local flow and drops queued callback data immediately. Controller teardown
clears all flow and callback state; there is no persistence or process-recovery
format.

The native boundary is `SessionBrowserAuthNativeAdapter`. Mobile iOS supplies
its Network.framework plus `ASWebAuthenticationSession` implementation whenever
the native module is linked. macOS supplies a one-shot loopback listener plus
default-system-browser implementation only for declarations with
`presentation.macos.kind == "default_system_browser"`. Android and builds
without their platform module inject the unavailable adapter. The macOS
declaration is optional for backward compatibility; omitting it leaves an
otherwise valid element unavailable on desktop.

The backend-contributed `session_browser_auth` element, explicit platform
presentation, and native capability together control ordinary session UI
exposure. Deterministic tests may inject another adapter without changing the
production protocol. Native fixture evidence does not by itself establish
hosted-provider support.

Focused verification:

```bash
npm --workspace @crystal-lattice/frontend-sdk test -- \
  src/plugins/sessionBrowserAuth.test.ts \
  src/plugins/sessionBrowserAuthController.test.ts
```