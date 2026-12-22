# Hosted bridge administration portal

See [requirements and acceptance evidence](requirements.md).

A bridge owner can invite a friend or review a
request from a browser using the hosted Crystal Lattice portal. The first
release includes the hosted interface and Authentik email delivery. Operators
need no local process, CLI, AWS account or Authentik administration session
for everyday use. See the [technical design](technical-spec.md)
and [delivery requirements](requirements.md).

## Public website and accounts

The shared bridge address opens a public landing page with **Getting started**,
**Sign in** and either **Register** or an invitation-only notice. Sign-in from
this page opens `/portal` with the person's name, email, bridge access status,
copyable bridge address, setup steps and **Sign out**. A pending, declined or
disabled membership can still have an active identity. Show its status without
opening a connection. Deactivated identities cannot use the portal.

**Overview** shows status and the bridge address. **Getting started** includes
installation and documentation links, a configuration example for the current
bridge, commands and client instructions. **Account** shows the name, email
and available linked methods. Method management stays with the issuer.

First sign-in and the next sign-in after explicit logout always require fresh
authentication, even when the browser already has an identity session. After
portal session loss a warm browser asks **Continue as [name]?** with **Not you?**
for switching. Entering credentials should not lead to a second confirmation.
Signing out of the portal does not revoke the server or other app sessions.

Operators can open **Administration** and return through **My account** with
the same session. Authentik administration uses `/if/admin/` on the separate
identity origin. Visiting that origin's root returns to the bridge landing page.

## Administrator experience

The administration address is `/admin`. The page identifies
which bridge is being managed. **Sign in** uses Authentik. An administrator
returns to the portal with three destinations. A regular user sees no directory,
invites or administrative controls. Administrator access and permission to use
the bridge are separate. The deployment owner retains the Authentik admin
interface on the identity hostname for setup, recovery and diagnosis.

| Page | What the administrator sees | Actions |
|---|---|---|
| **Invitations** | Outstanding invitations and expiry dates | **Invite user** opens a form. Offer **Copy link** and **Revoke** for both types, plus **Send email** for email invitations. |
| **Requests** | Verified applicant, identity provider when available, request time and review status | **Approve** or **Decline** for the selected account |
| **Users** | Name, address, account state and bridge access shown separately | **Invite user** opens a form. A selected user offers **Enable bridge access** or **Disable bridge access** when eligible. |

Choose **Email** (default) or **Username**, enter the recipient and select
an expiry. The default is seven days. **Create invitation** saves a single-use
link and opens its details with the recipient, link and local expiry.
Creation never sends mail. The operator can copy either link and, for an
email invitation, independently send or resend it to its fixed address.
Keep the same link and expiry. A failed delivery leaves the link usable.
Distinguish a mail request from delivery and acceptance. Replacing an expired,
withdrawn or interrupted invitation requires a fresh link.

For an existing account, show its current access and offer review of that
specific identity. An address match alone never grants access or combines
accounts. If several identities match, the administrator must identify the
right account. This includes Apple private relay addresses. Withdrawing an
unused invitation and disabling an enrolled user's bridge access are separate
actions. Show the target and effect before disabling access. Explain that an
existing connection may continue until its current access token expires.
Preserve other groups and whole-account status.

Example records on a small deployment illustrate which action belongs to each
state. Names and addresses are illustrative.

| Person | Status | Available action |
|---|---|---|
| Alice | Invitation outstanding | Copy link, revoke or email the fixed address |
| Jordan | Awaiting review | Approve or decline |
| Taylor | Account active, bridge enabled | Disable bridge access |
| Casey | Account active, bridge disabled | Enable bridge access |
| Sam | Account inactive | Explain that the identity owner must review the account |

## Invited registration

1. Alice receives the private link directly or by email. A preview leaves
   it usable. Alice chooses **Continue** to enroll.
2. For an email invitation, verify the fixed mailbox. For a username invitation,
   show the assigned username read-only and ask for an email address. Anyone
   with the latter link may claim that username after verifying a mailbox.
   After verification the recipient chooses a display name and a password
   or an enabled social sign-in method. No username selection is required.
   Confirm the association before linking a private relay. A completed invitation
   enables this user's bridge access without a second approval. An expired,
   withdrawn or used invitation cannot enroll another person. Offer a way to
   contact the administrator for a replacement if enrollment was interrupted.
3. On success, show a mobile-friendly Crystal Lattice page with the actual
   bridge address, a copy action and applicable installation and help links.
   No Authentik dashboard or admin permission is needed.

> **Welcome to Crystal Lattice**
>
> Your account is ready.
>
> 1. Install Crystal Lattice Control on your phone or desktop.
> 2. On your computer, configure the Crystal Lattice server with the bridge
>    address below and sign in.
> 3. In Control, select this bridge and sign in with the same account. Your
>    connected servers will appear. Select a server to open it.
>
> **Copy bridge address** · **Download Crystal Lattice** · **Getting started**

If pairing is required, explain where the server displays the six-digit code.
Otherwise omit pairing instructions. A successful enrollment does not imply a
server is online. If the list is empty, explain how to start and sign in on the
computer. Ordinary app-initiated login still returns to the requesting app.

## Open registration with approval

When the owner enables registration, show **Register** on the signed-out
landing page. The applicant registers and verifies their email. The request appears
in **Requests** and Authentik emails the administrator a review link.
An expired or used verification link offers a way back to resend in the waiting
browser. An applicant can also restart with the same address and verify it again.
A failed or cancelled provider selection returns to the method chooser while
verification is valid. Reopening registration after leaving a provider must not
launch that provider again. After proof of the provider identity, explain an
existing link without identifying the account or moving the link.

The applicant sees the following confirmation after the request is saved.

> **Request received**
>
> Your request is in the administrator's review list. They'll respond soon.
> We'll email you when your access is approved.

The review link opens the selected request after administrator sign-in. Opening
the email or link cannot decide it. **Approve** enables bridge access for that
identity and triggers an Authentik email linking to the getting-started page.
**Decline** closes the request without granting access. The administrator can
see a decision already made by another reviewer. A failed notification leaves
the saved request or decision visible for follow-up.

With registration closed, a direct registration URL cannot bypass the setting.
Existing accounts and valid invitations retain their intended access. Apple
and Google identify a person through Authentik and follow the same access
policy. A successful provider login alone never authorizes a bridge account.

## Administration boundaries

Unused invitations default to seven days. Declining a request sends no email.
Reapplication requires manual follow-up. **Users** controls bridge access.
Direct account creation, password recovery and account-wide deactivation
remain with the identity administrator.
