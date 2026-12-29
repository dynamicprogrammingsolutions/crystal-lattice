# Hosted administration technical design

One Phoenix release serves the
compiled React application and a same-origin JSON API. Authentik owns user
identities, enrollment, group membership, mail delivery and its PostgreSQL
persistence. The portal runs independently of the Crystal Lattice agent
server and the Crystal Lattice Web application.

```text
Browser
  ├─ portal HTTPS origin → Phoenix → static React assets
  │                               → session and OIDC callback
  │                               → scoped JSON operations → Authentik API
  └─ identity HTTPS origin → Authentik → login and enrollment flows
                                       → worker → SMTP relay

Bridge → issuer discovery and signing keys → Authentik
```

The portal stays outside the relay's request path. It can stop or restart
without interrupting bridge connections or normal account login. See the
[product workflows](product-spec.md), [browser behavior](frontend-behavior.md)
and [deployment and mail configuration](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#hosted-portal-and-authentik-email).

## Project boundary

```text
bridge-admin/
├── backend/       Phoenix application, mix.exs, mix.lock and ExUnit tests
├── frontend/      React application, package.json, package-lock.json and tests
├── Dockerfile     build assets and an Elixir release, package one image
└── docs/          specifications and portal documentation
```

The frontend uses React, TypeScript, Vite, Tailwind CSS, shadcn/ui components
based on Base UI, and Lucide icons. Its own npm project owns its versions,
configuration, styles and assets. The backend has its own Mix project and
release. The complete portal build context is `bridge-admin/`.

The portal and Crystal Lattice Web share technology choices only. Each owns
its dependency graph, components, styles, assets and release schedule. The
portal builds from its own files and external packages. A developer may copy
and adapt a component or styling, retaining applicable notices. The receiving
project maintains that copy. Each project can change its appearance on its
own schedule. Matching styles are optional.

### Why this stack

Phoenix provides a familiar service runtime alongside the existing Elixir
services and leaves room for concurrent management operations. A prebuilt
React application supports more interactive views later while keeping a
single production process. The trade-offs are a separate browser build, a
JSON boundary and local maintenance of any copied UI. A smaller idle memory
figure alone does not determine capacity. Verify the complete deployment
under concurrent traffic and after it subsides.

## Request handling

| Component | Responsibility |
|---|---|
| React frontend | Render the account, operator and public pages, validate input for usability, and reconcile views with server results. |
| Phoenix endpoint | Serve versioned assets and page entry points. Own the OIDC exchange, server session, CSRF checks and authenticated JSON routes. |
| Elixir administration operations | Resolve deployment, operator and target identity. Enforce permitted transitions and reconcile ambiguous results independently of controllers. |
| Authentik adapter | Use the configured HTTPS origin, map stable IDs, page through scoped results and redact upstream errors. Never expose a general API proxy. |
| Managed identity flows | Collect credentials, verify addresses, apply enrollment policy and send email. Preserve each application's own return path. |

Use a normal browser navigation for sign-in. Phoenix handles the callback and
redirects to a validated local destination. The React app fetches only the
session summary, CSRF material and authorized data it needs. Keep provider
tokens, API credentials and PKCE verifiers on the server. An opaque session
cookie accompanies same-origin requests. Validate write authorization and
CSRF protection in Phoenix even when the frontend hides an action.

The URL layout reserves `/` for the public site, `/login` for OIDC initiation,
`/register` for the configured Authentik request flow, `/portal` for account
status, `/admin` and its named sections for operators, `/welcome` and
`/request-received` for public completion pages, and `/api/` for the portal's
own JSON operations. Keep login, callback, API and asset routes distinct from
browser navigation so a page fallback cannot swallow an API error or OAuth
callback. Serve only public deployment instructions at the completion URLs.
Loading them cannot authenticate, enroll or grant access. Keep personalized
responses and invitation disclosures out of shared caches.

The browser requests a list or a named operation on an opaque portal
reference. Phoenix resolves that reference within the current operator's
scope. After each mutation return the authoritative result or re-read before
showing the new state. Preserve the difference between an access decision,
a mail request and confirmed delivery. Treat the Authentik paths below as
server-side integration details.

Deployment bootstrap uses the public Authentik API to bind the first human
operator and provision the service identity. At runtime Phoenix reads the
managed operator group and calls dedicated flow executors. The issuer selects
eligible external users and outstanding invitations and rechecks authorization
for each operation, including references selected from a filtered list.

## Administrator identity and authority

The confidential `crystal-bridge-admin` client retains its issuer, audience
and `hashed_user_id` subject mapping. On shared origins it admits active bridge
members, verified managed applicants and former members, and eligible named
operators. A separate administration origin retains operator-only login.
The portal-specific `crystal_portal` scope supplies the indexed user key in
the validated ID token. Only the server session holds that key and subject.
A signed `profile` lookup rechecks the subject, eligibility and current access
at the issuer. The browser cannot choose a lookup key or submit that command.
Return only name, email, access, operator flag, sign-in method labels and session
CSRF proof. Derive methods from a usable password and enabled managed OAuth
sources connected to this user. Keep source identifiers and credentials private.

1. Keep a strict HTTPS callback on the configured portal origin. For each
   administrative command, match `sub` against the active members of the exact
   `bridge-administrators` group. The reader has `view_group` on that group
   alone. The issuer independently checks current operator eligibility under
   the transaction lock. The owner assigns the first operator during bootstrap.
   Enrollment, social login and `bridge-users` membership grant no operator role.
2. Use authorization code with PKCE, one-use state and nonce. The backend
   exchanges the code and validates the expected issuer, signature, audience,
   nonce and expiry. Keep the existing public bridge client, issuer, scopes,
   subject mapping, device flow and social callbacks intact. Never accept a
   bridge access token as portal authorization.
3. Keep session state server-side. Use a rotated opaque, host-only `Secure`,
   `HttpOnly`, `SameSite=Lax` cookie, one hour lifetime, logout invalidation,
   CSRF tokens and same-origin checks for writes. An in-memory session store
   expires on restart. Login attempts expire after five minutes. Require
   current administrator authorization on each action. Fail closed if it
   cannot be verified. Redirect after login only to validated local paths.
4. Keep bootstrap credentials outside the running portal. Only the dedicated
   service token and the portal's private command key authorize flow requests.
   Verify the configured issuer's HTTPS certificate. Keep the key independent
   of the session secret, OIDC client secret and reader token.

### Portal login and sign-out

A failed portal authorization returns to `/?login=failed`. Consume the browser
attempt once and reject ambiguous or mismatched callback fields before code
exchange. Native error returns belong to the [originating client](../../../../../docs/development/specifications/bridge-account-authentication/technical-spec.md#login-attempts).

A successful callback also sets `__Host-cl-returning` for 30 days. It carries
only a flag, has the same cookie protections as the session and grants no
access. Clear it on explicit logout or revoked portal eligibility. Without it,
start `crystal-bridge-authentication` with a relative `next` value containing
the complete portal PKCE request. A returning browser enters the normal
issuer authorization endpoint.

The portal profile binds `crystal-portal-authorization` to the existing
always-required consent stage. `confirmation.expr` consumes the single-use
login marker from the managed login flow. Only matching fresh authentication
for this client, PKCE request, scope set and subject skips the account prompt.
When reusing the issuer session, display the name and allow a fresh login
through **Not you?** while preserving state and nonce. Keep the public bridge
provider and its consent policy independent. This works on existing hosts
with the managed sign-in blueprints, without replacing their base policy.

### Email and social sign-in

The managed Authentik profile uses `crystal-email-identification` in both
public flows. Its `password_stage` validates email or username and password
on one page. Require one case-insensitive match across both fields and the
same authenticated subject. Reject generated login names, conflicting legacy
identifiers and disabled identities. Keep MFA and superuser recovery intact.

After MFA, a password account without email must verify a new address before
login. Exempt the `akadmin` superuser. `mailbox.expr` binds a ten-minute
code to the pending account and submitted address. Recheck account state,
password version and address uniqueness under lock before saving. Record
mailbox verification against the UUID and address. Existing addresses do not
trigger a prompt. Accounts without a verification stamp must still provide
the required proof when adding a provider.

`data.user_settings` registers the pinned issuer extension for the managed
Apple and Google callbacks. It delegates state checking, code redemption and
profile verification to Authentik's provider clients, validates the Apple
issuer and applies the local account policy before creating a connection.
An existing source and provider identifier resolve to their original account.
Reject missing, disabled, conflicting or ambiguous accounts and never use an
ambient browser session to pick a different target. Require MFA when configured.

An ordinary managed account with a unique, verified mailbox can automatically
connect a matching, verified consumer Gmail address or a matching, verified
address shared by Apple. Other Google addresses, Workspace and unverified
matches need a one-use mailbox code. Private Apple relay requires explicit
consent and proof of the original account.

For privileged users, combine the provider name and account with Authentik's
password challenge. Only the built-in password backend qualifies. For a
verified provider identity the current browser session can satisfy this
check if its completed login event records a direct password login for the
same account and email less than five minutes ago, after the last password
change. Reject impersonation, user switching and delegated logins as proof.
Recheck the same event and its age under lock before saving. Keep the
configured MFA stage in every path. Issuer superusers remain outside the
social login surface. Recheck the target and source under lock, queue a security
notification through Authentik and preserve the original authorization
request. The public bridge client continues using PKCE and rotating refresh
tokens. The social source receives no ownership or administration authority.

### Signed authorization boundary

The pinned Authentik 2026.8.5 API accepted invitation creation for unrelated
flows with `add_invitation`. The service retains only object-level `view_group`
on `bridge-administrators`. It cannot directly create an invitation or change
membership. Instead, the `operations.yaml` blueprint installs dedicated
`crystal-admin-*` flows with an Authentik-owned prompt validation policy.

1. React submits a same-origin JSON POST with the session CSRF proof. Phoenix
   validates the operation and its exact argument set. The authenticated
   session supplies the operator subject.
2. Phoenix signs the action, arguments, operator, reader token digest, time and
   random nonce with HMAC-SHA256. It uses a fresh flow session per operation
   and follows the result only at the fixed executor path. The browser never
   receives the signed command, API token or service cookies.
3. Authentik validates the credential, route, signature and 60-second lifetime.
   An atomic add in the issuer's PostgreSQL-backed cache consumes the nonce for
   120 seconds. Up to five seconds of forward clock skew are allowed. Keep
   clocks synchronized. Do not clear the replay cache during the validity window.
4. Inside one transaction the policy locks the managed administrator group
   and rechecks the active human operator and direct membership. The fixed
   groups cannot carry roles, parent groups or superuser rights. Review and
   access operations lock the selected identity and check its current state.
   Successful operations emit the operator ID, action, opaque reference and
   outcome. Keep raw tokens, signed payloads, mail and invitation URLs out of
   logs. The caller sees only the scoped result.

The `*.expr` files are privileged, version-specific Authentik policy code.
Review them like issuer configuration, mount them read-only and retest after
issuer upgrades. They use the issuer's ORM and transaction manager. Phoenix
has no database access. A compromise of both the portal key and service token
would allow a caller to act as a known current administrator within these
flows. Protect and rotate both separately from bootstrap credentials.

## Invitations and recipient verification

The signed `invite` command requires `delivery: link`, a lifetime and exactly
one email or assigned username. The explicit delivery field prevents a new
portal from triggering automatic mail on an old issuer. Upgrade the issuer
and portal together. The issuer fixes the flow to `crystal-bridge-join` and
stores one target in `fixed_data`. Reject competing outstanding invitations
and existing identities case-insensitively. A list includes only an opaque
reference, recipient and expiry. Creation and explicit copy return the URL.
Only `resend` queues an invitation message, exclusively to the fixed email.
Withdrawing an unused invitation removes it. Existing email invitations retain
their URLs and expiry.

1. A preview stops at the continue page. Explicit submission consumes the
   single-use link. The server fixes the address or assigned username. The
   latter requires a recipient-supplied mailbox. Never use a submitted alias
   to set the account username.
2. `reserve.expr` reserves a disabled external identity with an unusable
   password under `users/bridge-unverified`. A unique temporary username and
   transaction distinguish competing attempts. The Email stage sends the
   recipient a separate verification link. Authentik uses the intended email
   address as `pending_user_identifier` for the confirmation display. The
   pending identity stores the assigned alias until activation. Reissue
   rotates the reservation generation, invalidating a previous verification
   even in an open browser.
3. After verification `complete.expr` checks the restored flow token, target,
   reservation and address under a row lock. The verified recipient can choose
   a password or, when enabled, an Apple or Google identity. The password
   flow collects display name on a separate profile page and retains it in the
   server-side enrollment plan. The credentials page contains only the read-only
   `autocomplete="username"` input and both `new-password` fields, in that order.
   Use `type="email"` for a verified email and `type="text"` for an assigned
   username. Only the reservation determines the account that
   receives the password. Recheck any
   assigned username and preserve it on activation. Otherwise generate an
   internal identifier. Bind the provider
   callback to that reservation, confirm the address and reject existing
   connections. A social account begins with an unusable local password. The final transaction activates the user under `users/bridge`
   and grants `bridge-users` for an invitation. Existing completed accounts
   cannot be claimed by an email match. The fixed redirect opens `/welcome`.

## Registration, approval and notifications

`BRIDGE_ADMIN_OPEN_REGISTRATION` defaults to false. When enabled the portal
links to `crystal-bridge-request`. Authentik checks this setting on entry,
reservation and completion. The same verification path records an active
identity with only `bridge-pending`, a random request ID, a timestamp and
an authenticated mailbox reference. The applicant sees `/request-received`.
The sign-in and provider callback flows retain their own destinations.

A public restart may reuse only a disabled, unprivileged external reservation
with the matching temporary username, an unusable password, no assigned alias
and a public generation (32 lowercase hex digits). Preserve the generation
so a restart by someone else cannot invalidate a valid link. An invitation
uses its `cl-portal-` name. Reissue marks the previous generation `reissued-`
until the replacement is consumed. Every restart still requires mailbox proof.

The issuer checks verification links before opening the flow. A consumed link
can continue only in its verified session until expiry. A different valid link
starts from its own saved context. The provider redirect runs once and leaves
the chooser in the session. A matching OAuth state, a live verified enrollment
and the expected provider are required to recover a failed callback. Only a
validated provider identifier can trigger an existing-link notice. Log the
provider and failure category without addresses, provider data or tokens.

Review links contain just a request reference. Following one can only select
a pending item. A decision requires confirmation and a signed POST. Authentik
checks the active target, matching request, unchanged mailbox and pending
membership. Approval adds bridge membership and clears pending membership.
Decline closes the pending request without a grant. A second reviewer sees a
stale result. Direct changes cannot bypass a pending review or target a
privileged, service, inactive or unrelated identity. Removal leaves the
account and unrelated groups intact. Inherited access requires review at the
issuer. Removing membership alone allowed refresh on the pinned issuer. The
portal disable operation also revokes refresh grants and removes outstanding
authorization and device codes for that user and the `crystal-bridge` provider
inside the same transaction. The account, unrelated applications, and other
users' grants are unchanged. Direct group edits outside the portal bypass this
operation. Existing signed access tokens respect the
[token expiry boundary](../../../../../docs/development/specifications/bridge-connectivity/authentication.md#normalized-verified-identity).

## Mail workflows

| Message | Trigger and destination |
|---|---|
| Invitation | Explicit **Send email** for a fixed address, with the bridge address and expiry |
| Address verification | Email stage for the reserved identity, or a code for a password account missing its first mailbox |
| Review request | Verified standalone registration, to eligible members of `bridge-administrators` |
| Approval | Committed decision or explicit notification retry, to the verified applicant |

The portal supplies Crystal Lattice HTML and plain-text mail templates. The HTML embeds the brand icon and displays the product name as
text. Invitation and verification messages include an expiry and a copyable
link. Verification messages never interpolate the temporary username.

Authentik's worker handles [SMTP delivery](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#mail-delivery).
Portal responses distinguish queue submission from delivery. Retry mail
independently of a saved invitation or access decision. Declining a request sends no email. The portal does not automate reapplication.

## Future management features

The administration service runs independently of the relay's Erlang cluster.
A future monitoring page could consume a restricted management API and use
Phoenix Channels for live updates to authorized browsers. Bridge nodes would
collect usage and enforce limits. Distributed accounting would own durable
aggregation, deduplication and quota decisions. The portal could show those
results and submit policy changes. Traffic must continue independently of
portal availability.

Monitoring, usage limits and real-time updates remain future directions.
A future CLI could reuse Elixir administration operations while keeping its
own authentication and input handling separate from the browser controllers.
