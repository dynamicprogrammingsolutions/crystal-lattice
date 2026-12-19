# Hosted bridge administration portal

**Target experience · Partially implemented.** See [delivery status](requirements.md).

A bridge owner can invite a friend or review a
request from a browser using the hosted Crystal Lattice portal. The first
release includes the hosted interface and Authentik email delivery. Operators
need no local process, CLI, AWS account or Authentik administration session
for everyday use. See the [technical design](technical-spec.md)
and [delivery requirements](requirements.md).

## Administrator experience

The main administration address opens the portal at `/`. The page identifies
which bridge is being managed. **Sign in** uses Authentik. An administrator
returns to the portal with three destinations. A regular user sees no directory,
invites or administrative controls. Administrator access and permission to use
the bridge are separate. The deployment owner retains the Authentik admin
interface on the identity hostname for setup, recovery and diagnosis.

| Page | What the administrator sees | Actions |
|---|---|---|
| **Invitations** | Outstanding invitations and expiry dates | **Invite user** opens a form. Each invitation offers **Copy link**, **Resend** and **Revoke**. |
| **Requests** | Verified applicant, identity provider when available, request time and review status | **Approve** or **Decline** for the selected account |
| **Users** | Name, address, account state and bridge access shown separately | **Invite user** opens a form. A selected user offers **Enable bridge access** or **Disable bridge access** when eligible. |

**Example invitation form**

```text
Invite someone to Crystal Lattice

Email address        [ alice@example.com     ]
Invitation expires   [ 7 days              ▾ ]

[ Cancel ]   [ Send invitation ]
```

The administrator can enter just the email and send. Seven days is the
preview default for an unused link. Show the actual expiry
time and time zone. The administrator never chooses a flow, group, temporary
password or token. Show which address was submitted and distinguish a mail
request from confirmed delivery. Offer **Copy link** on the saved invitation as a
deliberate action. A repeated click or mail retry should refer to the same
valid invitation. Replacing an expired, withdrawn or interrupted invitation
requires a fresh link. For example, after a mail request show **Invitation
created for alice@example.com. Email requested.** If the request fails,
keep the outstanding invitation visible with **Resend** and **Copy invitation
link**. Never label an invitation accepted based on a mail response.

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
| Alice | Invitation outstanding | Resend, copy link or revoke |
| Jordan | Awaiting review | Approve or decline |
| Taylor | Account active, bridge enabled | Disable bridge access |
| Casey | Account active, bridge disabled | Enable bridge access |
| Sam | Account inactive | Explain that the identity owner must review the account |

## Invited registration

1. Alice receives a Crystal Lattice email identifying the deployment, expiry
   and **Accept invitation** link. Opening a preview or loading the first page
   leaves the invitation usable. Alice chooses **Continue** to enroll.
2. Authentik verifies the intended mailbox. The recipient chooses a display
   name and a password or an enabled social sign-in method. No username is
   requested. Confirm the association before linking a private relay. Display
   the intended address without allowing substitution. A completed invitation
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

When the owner enables registration, show **Request access** on the sign-in
page. The applicant registers and verifies their email. The request appears
in **Requests** and Authentik emails the administrator a review link.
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

## Product decisions still open

Confirm the invitation lifetime, whether decline sends an email and how a
person can reapply. Decide whether the portal also needs direct account
creation, password recovery and account-wide deactivation. The preview **Users** page limits changes to bridge access. A CLI can reuse the same
operations independently of the hosted release.
