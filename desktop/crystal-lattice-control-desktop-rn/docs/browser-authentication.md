# Browser authentication

## Sign a server into the bridge

Connect directly to the server and choose **Log in to bridge** in the Sessions
header or in its **Bridge sign-in required** banner. The header button is pinned
by default. If you have customized the header, you can find it in **Sessions
actions**. This works before creating your first chat session.

Complete sign-in in the Mac's default browser and leave the Desktop status
window open until it reports completion. Desktop forwards the callback to the
server you selected. That server saves the credential and reconnects to the
bridge. Closing the status window during sign-in cancels the attempt.


Your first login and the first login after **Log out** or **Switch account** ask
for your account again, even if Authentik is open in the browser. After ordinary
credential expiry, the app first tries to refresh the saved login. If another
browser sign-in is needed, it can reuse the same account's browser session.
Every interactive login stops in Authentik at **Sign in as <account name>?**,
even when signing in again as the same user. Select **Continue** to authorize
the login. Closing or canceling the browser before approval leaves the previous
account context in place. Routine background refresh does not open this page.

## Sign in to a session provider

An applicable session can contribute a provider-owned browser login action to
the ordinary **Session actions** menu. On macOS, selecting that action:

1. binds the provider-declared callback port on `127.0.0.1`;
2. starts the login against the selected session and advertises the matching
   `http://localhost:<port>/<path>` redirect;
3. opens the authorization URL in the default system browser;
4. receives one callback and forwards its complete URL to the exact
   originating connection, session, plugin, and callback element;
5. shows a fixed pending, completed, failed, canceled, or expired status in a
   small non-modal macOS window.

The status window is hosted by the desktop native window manager. It does not
use React Native `Modal`, does not block the main application window, and
remains available when focus moves to the system browser. Closing an active
status window cancels the matching login and closes its localhost receiver.

This UI-owned path works with a backend on the local Mac or a remote host
because the browser and callback receiver run on the Mac. No public callback
relay is involved. Closing a connection or canceling the status closes the
receiver immediately; a matching cancellation can be delivered when that
same connection returns before the provider attempt expires.

The authorization URL is visible only in the default browser. Callback URLs,
authorization codes, OAuth state, PKCE values, and tokens are not shown or
saved by the desktop app. OAuth validation, token exchange, refresh, and
credential persistence remain provider-plugin responsibilities.

Providers may also support a backend-owned loopback login for terminal or
same-host use. That path remains independent. Device code remains available
when contributed by the provider, and Android browser login remains
unavailable until its separate Custom Tabs plus localhost receiver adapter is
implemented.