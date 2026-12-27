# Manage bridge users

If you installed the [administration portal](../../bridge-admin/docs/index.md#invite-someone),
open **Administration → Invitations → Invite user** to create a link. You can
copy either kind of link. Only an email invitation offers **Send email**.

For direct administration, open `/if/admin/` on the authentication hostname. The
[Authentik deployment profile](authentik-deployment.md) installs the
`Crystal Bridge` application, the `bridge-users` group, and an invitation
enrollment flow.

An active Authentik account and membership of `bridge-users` are both required
for bridge access. Creating an account does not grant administrator privileges.
The base installation uses local usernames and passwords. The managed
[administration portal](../../bridge-admin/docs/index.md) accepts an email or
username with the password. `akadmin` can sign in without email. Other users
without an address add one and verify it on first sign-in. New registrations
always verify email. Assign a username when creating an invitation or leave
it to the system. Resolve conflicts between usernames and email addresses
before upgrading.
A superuser without a usable email can open `/if/flow/crystal-operator-recovery/?next=/if/admin/`
on the issuer and use the existing username, password and configured MFA.
This recovery entry is available with the managed portal profile.
Apple and Google can
be configured separately.

## Sign in as the first administrator

On the first start with an empty database, the deployment's
`AUTHENTIK_BOOTSTRAP_PASSWORD` initializes the `akadmin` password.
`AUTHENTIK_BOOTSTRAP_EMAIL` is optional. Open `/if/admin/` on your Authentik
hostname and sign in as `akadmin`. The user dashboard can say **No Applications
available** because the bridge policy grants access to members of `bridge-users`.
Select **Admin interface**, or open `/if/admin/` on the same hostname. Under
**Applications > Applications**, you should see **Crystal Bridge** even before
you create your first bridge user.

The bootstrap values are read on initial startup. Editing them later does not
reset an existing account's password. Keep the database when updating the
deployment. An API bootstrap token is optional and is unnecessary for manual
user administration.
For an AWS installation, retrieve the initial password using the
`admin-password` command for the deployment helper you used; no SSH session
is needed.

Check these objects before creating users:

- **Applications > Applications:** `Crystal Bridge`.
- **Directory > Groups:** `bridge-users`.
- **Flows and Stages > Flows:** `crystal-bridge-invitation-enrollment`.
- **Applications > Applications > Crystal Bridge > Policy / Group / User
  Bindings:** the `Crystal Bridge users` policy is bound.

If these are missing, check the worker and blueprint status before proceeding.
Do not grant all accounts access to work around an unapplied blueprint.

## Add the first bridge user directly

1. In the Admin interface, open **Directory > Users** and select **New User**.
   Choose **External User** and select **Next**. Enter a **Username**, **Display Name**
   and **Email Address**, leave **Active** enabled, keep the default **Path**
   and select **Create**.
2. Open the new user's username in **Directory > Users**. On **Overview**,
   under **Recovery**, select **Set password**. Enter the password and select
   **Set Password**. Give the user the credentials through your private channel.
3. On the user's **Groups** tab, select **Add to existing group**, then the
   **+** button beside **Groups to add**. Select `bridge-users` and select
   **Confirm**, then **Add** in the add-group dialog. Check that `bridge-users`
   appears on the user's **Groups** tab. This membership grants bridge access.
4. Start a Crystal terminal/server login using your deployed bridge URL.
   Open the displayed device-login URL in a private browser window and sign
   in as the new user. This keeps the login separate from your administrator
   session.
5. Log into the same bridge account on desktop or mobile. The registered
   server should appear. With pairing disabled, selecting it needs no code.

Use a regular account for this check. The administrator need not be
added to `bridge-users` unless you also want that account to use the bridge.

## Invite a user who may use the bridge immediately

1. Open **Directory > Invitations** and create an invitation.
2. Enter a **Name** using letters, numbers, underscores or hyphens, such as
   `friend-invite-1`. Choose `crystal-bridge-invitation-enrollment` as the flow,
   choose an expiration, enable **Single use**, and save.
3. Expand the invitation and copy its enrollment link. Share that link
   privately. Sending it yourself does not require SMTP configuration.
4. The recipient opens the link while signed out and chooses their username,
   password, name and email.
5. Check the resulting account under **Directory > Users** and its membership
   of `bridge-users`.

The committed invitation flow creates an active account and automatically adds
it to `bridge-users`. An invitation therefore grants bridge access; send one
only to someone you intend to enable. The flow rejects enrollment without a
valid invitation. Delete an unused invitation to withdraw it.

Using Authentik's **Send via Email** additionally requires working outbound
email configuration. Email delivery is optional for the first demo. An email
entered during enrollment is not verified by this flow.

## Optional self-registration with administrator approval

Keep invitation-only enrollment for the simplest trusted-user setup. If you
want people to register before you approve bridge access, create a separate
enrollment flow. This preserves the invitation flow and its automatic access
grant.

1. Under **Flows and Stages > Flows**, create a flow named
   `Crystal Bridge registration`, slug `crystal-bridge-registration`,
   designation **Enrollment**, authentication **Require unauthenticated**.
2. Under **Flows and Stages > Stages**, create a **User Write Stage** named
   `crystal-bridge-registration-user-write`. Set **User creation mode** to
   **Always create**, **User type** to **External**, and **User path template**
   to `users/bridge-pending`. Leave **Create users group** empty and
   **Create users as inactive** disabled.
3. In the new flow's **Stage Bindings**, bind the following stages:

   | Order | Stage |
   |---|---|
   | 10 | `crystal-bridge-invitation-credentials` |
   | 15 | `crystal-bridge-invitation-details` |
   | 20 | `crystal-bridge-registration-user-write` |
   | 100 | `crystal-bridge-invitation-user-login` |

   Do not bind the invitation stage or the invitation user-write stage.
   The shared prompt and user-login stages do not grant group membership.
4. To show a registration link on the default login page, edit
   `default-authentication-identification` under **Flows and Stages > Stages**
   and select the new flow as **Enrollment flow**.
5. Test in a private browser session. Register a new account and confirm it is
   active but absent from `bridge-users`. It can sign into Authentik but
   must be denied authorization for Crystal Bridge.
6. To approve it, open **Directory > Users**, review the account and add it to
   `bridge-users`. Ask the user to retry bridge login.

Active account registration is distinct from permission to use the bridge.
This procedure does not verify email addresses. If email verification is
needed, configure and test an Email stage and outbound email separately.

To disable new registrations, clear the Identification stage's **Enrollment
flow** and remove the separate registration flow or bind an always-deny policy
to it. Removing only the login-page link does not disable a directly opened
registration URL. Existing accounts keep their current access.

Do not enable **Continue flow without invitation** on the committed invitation
stage: its user-write stage grants `bridge-users`, so that change would give
uninvited registrants immediate bridge access. Keep manually managed
registration objects separate from the file-managed invitation blueprint.

## Enable, suspend or remove access

- **Enable a registered account:** ensure it is active and add it to
  `bridge-users`.
- To suspend bridge access, remove `bridge-users` membership and revoke the
  user's outstanding refresh grants for the Crystal Bridge application.
  On Authentik 2026.8.5 a group change alone allowed the existing client to
  renew. If your deployment includes the [administration portal](../../bridge-admin/docs/index.md),
  **Users → Disable bridge access** performs both steps for eligible accounts.
- **Suspend the whole account:** deactivate it under **Directory > Users**.
  Reactivation restores its existing group memberships; review those before
  enabling it.
- **Withdraw an unused invitation:** delete the invitation. This does not
  revoke an account that has already enrolled.

An already issued access token may remain valid until it expires. The
bundled provider uses ten-minute access tokens. Open channels close at
expiry. HTTP verification allows an additional 30 seconds of clock skew by
default. A saved connection credential cannot renew a login.

## Check account access

Use two regular test accounts and keep the administrator session separate.
Verify direct creation, one-use invitation enrollment, login from a configured
server, same-account server discovery, and rejection of the other account's
server. If enabling self-registration, check denial before group approval and
success after approval. Check logout/relogin and account disablement.

Record usernames and outcomes, never passwords, access tokens or invitation
links. Local password login works without Apple or Google configured.

Upstream references: [user administration](https://docs.goauthentik.io/users-sources/user/),
[invitations](https://docs.goauthentik.io/users-sources/user/invitations/),
[User Write stage](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/user_write/),
and [Identification stage](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/identification/).