# Bridge administration

Install on [single-host EC2](../../bridge-elixir/docs/ec2-single-host.md#add-the-administration-portal)
or a [prepared Docker host](../../bridge-elixir/docs/remote-docker-deployment.md#add-the-administration-portal).
Existing installations can continue to [manage users through Authentik](../../bridge-elixir/docs/authentik-users.md).

## Invite someone

Open the administrator address and sign in with the operator account. Check
the bridge address in the sidebar. On a phone, open the menu at the top left.

1. Open **Users** or **Invitations** and select **Invite user**.
2. Enter the email address, keep the seven-day expiry or choose another
   lifetime, then select **Send invitation**.
3. In **Invitations**, select the recipient to see the exact expiry in your
   time zone and the available actions.

- **Copy link** reveals a private enrollment link. Share it only with the intended recipient.
- **Resend** requests email delivery again with the same link and expiry.
- **Revoke** withdraws an unused invitation. It does not remove existing access.

An email request means Authentik accepted the handoff. Delivery may still
fail. Check the recipient and the list before retrying. If enrollment stopped
after the invitation was consumed, enter the same address to issue a fresh
invitation. An existing completed account requires a separate access decision.

## Accept an invitation

Open the invitation, continue and check the read-only email address. Use the
second message to confirm your mailbox. With Apple and Google enabled, choose
**Continue with Apple**, **Continue with Google** or **Email and password**.
Enter your display name. For a provider, confirm the account shown on screen.
For local sign-in, choose a password. Follow the welcome page. Sign in to the server and Control with the same
account and bridge address. If you see no servers, check that your server is
running and signed in.

## Sign in with an existing account

On the sign-in page enter your email and password together, or choose
**Continue with Google** or **Continue with Apple** when available. To link
a new provider, use the same address as your Crystal Lattice account.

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
**Request access** when available.

## Review registrations

When registration is open, **Request access** appears on the signed-out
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
