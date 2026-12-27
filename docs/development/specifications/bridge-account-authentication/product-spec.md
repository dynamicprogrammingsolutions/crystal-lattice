# Bridge account sign-in and recovery

## Mobile accounts

Mobile starts with a default bridge and supports additional saved bridges.
The top-right Home account menu provides login, status, account switching
and logout before any server is selected. Account settings provide a default
OIDC issuer and public client ID that the user can change.

Each bridge advertises its own profile. Bridges with a matching issuer and
client can reuse a session when audience and scopes are compatible. A login
for another profile keeps the global account independent.

Authentication-enabled bridge entries expose targeted login. On mobile,
**Log in** and **New session** use the saved connection card and Sessions
header action bars. Both are pinned by default. The overflow menus retain
available actions when unpinned. Card preferences are shared across cards,
while Sessions pins are per connection. A saved empty layout remains empty.
The selected bridge's login stays enabled in Sessions when the backend is
disconnected. The Connections section header has no account login/logout
controls. Client-owned standard recovery banners remain usable
before backend access and dispatch their own login follow-up.

The global **Log in** action opens the configured provider chooser. The
[Authentik integration](authentik-integration.md) defines the hosted options.
Use the selected bridge's profile when login begins on a saved connection,
even when another profile is signed in globally.

A saved server may belong to a different account. Pause its connection and
background requests while preserving the pairing. Offer **Switch account**
on the standard banner. Canceling a switch preserves the previous login.
Returning to the owning account restores access without a new code while the
bridge still accepts the pairing.

## Desktop and terminal

On Desktop, **Log in to bridge** is pinned by default in the connected server's
Sessions header. The same action is available from the **Bridge sign-in
required** notification. The Mac opens its system browser. Success signs the
server into the bridge and resolves the notification. A terminal can initiate
device authorization, including on a server with no local browser. Only show
a manual code when the provider requires the person to enter it.

The [Sessions action model](../sessions-actions/index.md) defines pinning and
menu behavior. [Notifications](../notifications/index.md) and
[action displays](../action-display/index.md) define presentation and follow-up
invocation. The login target always stays bound to its original account or
server.

## First login, logout and recovery

First login, login after explicit logout and switching accounts require fresh
authentication. After credential entry the browser returns directly to the app. A recovery that reuses a
signed-in browser account displays **Continue as [account name]?**, even for
the same account. **Not you?** permits a fresh sign-in in the same attempt.
Canceling before approval keeps the old account context. Desktop and mobile
complete the callback without a second prompt. iOS may separately present the
system domain-consent prompt.

A short-lived access token expiring normally does not sign a user out. Renew
silently while the grant allows it. A temporary outage preserves the saved
login. If a grant is rejected, show a clear sign-in action for the affected
profile and stop repeated attempts until a new login. A terminal device grant
always requires deliberate browser approval. See [renewal and recovery](technical-spec.md#server-renewal-and-recovery).
