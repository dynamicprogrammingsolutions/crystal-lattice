# Bridge accounts and administration

Install on [single-host EC2](../../bridge-elixir/docs/ec2-single-host.md#add-the-administration-portal)
or a [prepared Docker host](../../bridge-elixir/docs/remote-docker-deployment.md#add-the-administration-portal).
Existing installations can continue to [manage users through Authentik](../../bridge-elixir/docs/authentik-users.md).

## Open your account

Visit your bridge address in a browser. Select **Sign in** to open your
portal. On your first visit and after **Sign out**, choose a sign-in method
again. If your portal session expires while Authentik is still signed in,
confirm the displayed account or select **Not you?** to switch. Signing out
of the portal leaves the server and your other apps signed in.

On a phone, open the menu at the top left. On desktop, use the sidebar.

| Page | What you can do |
|---|---|
| **Overview** | Check your access status and copy the bridge address. |
| **Getting started** | Find installation options, copy the configuration for this bridge, and follow the login and startup commands. |
| **Account** | See your name, email and connected sign-in methods or sign out. |
| **Administration** | Manage invitations, requests and users if you’re an operator. Select **My account** to return. |

When registration is open, select **Register** and follow the email verification
instructions. An administrator reviews your request before you can connect a
server. Invitations work even when public registration is closed. On installations
with a separate administration address, use that address for operator sign-in.

### Resume registration

Open the newest verification email. If the link has expired, select **Return
to verification** and then **Resend Email** in the browser where you started.
In a new browser, choose **Restart registration** or **Register**, then enter
the same email address to receive a fresh link. If you started with an invitation
and can no longer reach verification, ask the administrator for a replacement.

If you cancel Apple or Google sign-in, choose a different method or try again.
If the provider leaves you on its page, reopen **Register** in the same browser.
While your email verification is valid, you can continue at the method chooser.
If the provider is already connected to a Crystal Lattice account, sign in to
that account or use another method for the new account.

## Invite someone

Open the administrator address and sign in with the operator account. Check
the bridge address in the sidebar. On a phone, open the menu at the top left.

1. Open **Users** or **Invitations** and select **Invite user**.
2. Choose **Email** and enter the recipient's address, or choose **Username**
   and assign a username. A username can contain letters, numbers, dots,
   underscores, plus and minus signs. Leave the expiry at seven days or change it.
3. Select **Create invitation**. The details page shows a private link and
   expiry. Creating the invitation sends no email.
4. Use **Copy link** to share it privately. For an email invitation you can
   also select **Send email**, before or after copying. Both actions use the
   same link. A username invitation has no email destination.

Anyone who receives a username invitation can claim that username by
verifying their own mailbox. Share it only with the intended recipient.
Choose an email invitation to restrict enrollment to a particular address.

Reopen an outstanding invitation under **Invitations** to copy its link,
request another email or **Revoke** it. Sending again keeps the expiry. Authentik
may accept a mail request even if delivery later fails. If enrollment
was interrupted after the link was used, create a replacement. For an
existing account, review its access under **Users**.

## Accept an invitation

Open the link and select **Continue**. An email invitation shows the fixed
address. A username invitation shows the assigned username and asks you to
enter an email address. In both cases, follow the verification email before
choosing a password or an enabled social sign-in method. Enter your display
name on the profile page and set your password on the next page. Follow the
welcome page after completing registration. **Sign in as**
shows the email or assigned username to save with it. Sign in to your server and Control with
the same account and bridge address. No username selection is required.

## Sign in with an existing account

Use your email or assigned username with your password on the same page.
If your account has no email, add one and enter the code sent to that
address. You only need to do this once. The initial Authentik administrator
can sign in as `akadmin` without a mailbox.

When enabled, **Continue with Google** and **Continue with Apple** also
appear here. To link a provider, use the same address as your account.

- A verified personal Gmail address or a verified address shared by Apple
  connects automatically to an eligible account with a verified mailbox.
- If you receive a verification code, enter it on the sign-in page. The code
  works once for ten minutes. Keep it private.
- Administrators may need to enter their existing Crystal Lattice password.
  Check the provider and account shown, then select **Continue** to connect.
  A password login for that account in the same browser within the last five
  minutes can satisfy this check. Complete any additional authentication
  your account requires.

If you use **Hide My Email**, enter your existing account address and agree
to connect the Apple relay identity. Verify the original mailbox when asked.
A new connection triggers a security email. Contact the administrator if you
did not authorize it. If you have no account, use your invitation or select
**Register** when available.

## Review registrations

When registration is open, **Register** appears on the signed-out
portal. Applicants verify their address, choose credentials and see a request
receipt. A reviewer follows the email link, signs in, checks the selected
person under **Requests** and confirms **Approve** or **Decline**.
Only approval grants bridge membership. An approval message links to the
welcome page. **Resend approval** retries that message without another grant.

## Manage access

Search **Users** by name or address. Open the person’s details and check
the account and bridge status
before confirming a change. Removing bridge access leaves the account and
other memberships intact. Portal removal also revokes outstanding bridge
renewals for that identity. Previously issued access tokens can remain valid
until expiry. A direct group edit in Authentik bypasses this portal renewal
revocation. Refer inherited permissions and whole-account changes to the
identity administrator. The directory covers eligible external users in the
managed bridge path. It excludes privileged and unrelated accounts.

- [Administration specification](development/specifications/administration/index.md)
- [Compose setup](../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#compose-preview)
- [Run the disposable browser test](development/specifications/administration/testing-strategy.md#local-release-check)
