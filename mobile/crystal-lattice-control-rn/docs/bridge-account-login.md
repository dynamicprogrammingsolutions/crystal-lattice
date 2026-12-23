# Accounts and bridge login

Open the account icon at the top-right of Home and choose **Log in**. This
works before selecting a bridge or connecting to a Crystal server. Complete
sign-in in the system browser, then return to Crystal Lattice.

The sign-in page offers the methods enabled by its operator. A private
deployment can use an invited username/password account while its Apple and
Google integrations are being prepared.

When signed in, the account menu shows your account and sign-in server. Use
**Switch account** to open a fresh sign-in, or **Sign out** to
remove that account's saved credential.

On first login or after **Sign out** or **Switch account**, enter your credentials in the
browser. A fresh sign-in returns directly to Crystal Lattice. Your phone
saves a credential to keep you signed in and renews it automatically while
the provider allows it.

If the browser already has a signed-in account during recovery, check the
address or username on **Continue as …?**. Choose **Continue** to use that
account, or **Not you?** to sign in with another one. Canceling before approval
keeps the previous account unchanged.

iOS may also ask permission to open the sign-in website. That system prompt
is separate from account confirmation.

## Choose the main sign-in server

Choose **Account settings** in the account menu, or open **Home → menu →
Global Settings → Account**.

1. Enter the full issuer URL supplied by your authentication-server operator
   in **Login server URL**.
2. Leave **Public client ID** at `crystal-bridge-public` unless the operator
   supplies another public client ID.
3. Choose **Save account settings**.

The initial login server URL is:

```text
https://authdemo.crystallattice.dev/application/o/crystal-bridge/
```

Changing the main login server selects another account context. It does not
change the login settings advertised by an individual bridge.

## Connect through a bridge

From Home, choose **New connection → Bridge Service**. Open the default or a
saved bridge, or use **Add New Bridge** to enter another address.

A bridge that supports account login offers a **Log in** action on its
entry. The address form also offers login after discovering the bridge's
public authentication settings. If a connection needs login, use **Log in**
in its standard notification, then connect to the bridge and select a server.

To sign in again, use **Log in** (person icon) on the saved connection card
or in the **Sessions** header. Both use that bridge's login server. You can
still sign in from Sessions when the selected server is disconnected.

**Log in** and **New session** are pinned by default. If you have customized
the bar or space is limited, open **…** to find them. Tap the star to change
which icons appear. Connection cards share one layout. Sessions remembers its
own layout for each connection.

A bridge can use the main account when its issuer and public client profile
match and the credential supports its advertised token requirements. A bridge
using another login profile keeps a separate account. Signing in to or out of
that other profile does not change the main account menu.

Servers appear when they are registered with the bridge under your account.
The discovery view refreshes while it is open. If the bridge disables
six-digit pairing, selecting an owned server connects without a code.
Otherwise, enter the pairing code shown by the selected server.

Signing the phone in lets it discover your servers. The Python server also
needs its own bridge login to register. Its terminal command is:

```bash
crystal-lattice auth login bridge
```

Configure that server with the intended bridge URL first. See the
[bridge installation documentation](../../../bridge-elixir/docs/index.md)
for deployment and server setup.

## Saved accounts and recovery

Credentials use iOS Keychain or Android Keystore-backed storage. Ordinary app
settings hold the public issuer/client configuration, and saved connections
retain their separate bridge connection credentials.

Access tokens renew using the saved refresh credential. A temporary sign-in
service outage retains that credential. When sign-in needs attention, the app
uses its standard banner with a login follow-up.

If you open a server saved under a different account, select **Switch account**
from the banner. Sign in with the account that owns that connection. A linked
Apple or Google account works even if the browser remembers someone else.
The phone keeps your saved connections and pauses requests to servers owned
by the other account. Switching back restores the pairing.

If you cancel the switch, your current login stays in place. If the provider
denies access, use **Log in** to retry. If you leave the provider before it
returns, close the sign-in window to cancel.

Signing out affects the selected account profile and bridges sharing it.
Other login profiles remain separate. Signing the phone out does not sign the
Python server out or disable the user in Authentik.