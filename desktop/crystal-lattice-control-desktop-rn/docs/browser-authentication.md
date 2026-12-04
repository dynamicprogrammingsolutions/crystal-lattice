# Browser authentication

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