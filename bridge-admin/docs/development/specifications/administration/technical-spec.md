# Hosted administration technical design

**Selected architecture · Not implemented.** One Phoenix release serves the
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
| React frontend | Render the operator and public pages, validate input for usability, and reconcile views with server results. |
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

The proposed URL layout reserves `/` for the portal, `/welcome` and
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

Read users, groups and flow identifiers through `/api/v3/core/users/`,
`/api/v3/core/groups/` and `/api/v3/flows/instances/`. List outstanding invites
from the invitation collection filtered to the managed flow. Only show eligible
external users, access state and the minimum fields needed for review. Recheck
object ownership on the server even for items selected from a filtered list.
Resolve the portal OIDC subject to a stable Authentik user using a dedicated,
issuer-controlled claim or mapping. An OIDC subject need not equal a user PK.

## Administrator identity and authority

1. Provision a separate confidential OIDC application for the portal, with a
   strict HTTPS callback on its own origin. Bind it to a dedicated non-superuser
   administrator group. The deployment owner assigns the first named operator
   during bootstrap. No one can claim that role by registering first, using a
   social source, accepting an invitation or joining `bridge-users`.
2. Use authorization code with PKCE, one-use state and nonce. The backend
   exchanges the code and validates the expected issuer, signature, audience,
   nonce and expiry. Keep the existing public bridge client, issuer, scopes,
   subject mapping, device flow and social callbacks intact. Never accept a
   bridge access token as portal authorization.
3. Keep session state server-side. Use a rotated opaque, host-only `Secure`,
   `HttpOnly`, `SameSite=Lax` cookie, bounded lifetime, logout invalidation,
   CSRF tokens and same-origin checks for writes. An in-memory session store
   fits a single instance if re-login after restart is acceptable. Require
   current administrator authorization on each action. Fail closed if it
   cannot be verified. Redirect after login only to validated local paths.
4. **Proposed API credential** — use a dedicated restricted service identity
   behind the portal. Bind the human operator to each audit event and use a
   separate, current role check on the verified session subject. Grant only
   the Authentik object permissions needed for the managed flow, invitations,
   selected users and membership changes on the bridge groups. Exclude
   superusers, service accounts, administrators and unrelated groups from
   editable targets. Never mount the deployment's bootstrap token, operator
   AWS profile, Docker socket or PostgreSQL credentials in the portal.

Authenticate to a fixed HTTPS Authentik origin and verify its certificate.
Expose named actions only. The browser cannot supply API paths, templates,
flow IDs, arbitrary attributes or destination groups. Test permission boundaries
against the pinned release before choosing the final credential model. If the
API cannot scope a sensitive operation, keep that operation out of the role
and review a narrower Authentik flow. Never substitute superuser credentials.
See the [OAuth provider](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/)
and [role and object permissions](https://docs.goauthentik.io/users-sources/access-control/permissions/).

## Invitations and recipient verification

- Resolve the dedicated enrollment flow and `bridge-users` by configured
  identity. Check that the selected flow requires an invitation. The backend
  creates one invitation per recipient via `POST /api/v3/stages/invitation/invitations/`
  with a generated slug, flow UUID, `single_use`, UTC `expires` and server-set
  `fixed_data` for the intended email. Store no password in the invitation.
- Call `POST /api/v3/stages/invitation/invitations/{uuid}/send_email/` with
  `email_addresses` containing that recipient alone. Authentik constructs the
  enrollment URL from the request host and scheme. Use the public HTTPS identity
  origin through the trusted proxy. A `204` establishes only that the API
  accepted the request. Re-read outstanding invitations before retrying an
  ambiguous create. Resend a valid invitation without extending its expiry.
  Revoke an unused invitation with the scoped resource's `DELETE` operation.
- Treat the UUID as a bearer credential because it appears as `itoken`.
  Use opaque portal references in lists and forms. Reveal a URL only on an
  authorized copy action, with caching disabled. Never log query strings,
  invitation API paths containing UUIDs, OAuth responses, credentials or
  email bodies. Use a no-referrer policy and avoid third-party assets on
  token-bearing pages. Review Authentik events, edge and worker logs too.
- The current `crystal-bridge-invitation-enrollment` runs the Invitation stage
  first and later asks for an editable email. In the pinned 2026.8.5 image,
  `authentik/stages/invitation/stage.py` consumes a single-use invite when the
  stage runs. Put an explicit user submission before that stage. Keep the
  invitation mandatory and bind the final verified email to the invitation
  server-side. Reject mismatches and replay, including concurrent redemption.
  Prove the race behavior before release. Missing invitations alone are not
  evidence of successful enrollment. Reissue after an interrupted consumption
  only after checking for a completed account. Keep the expiry for unused
  invitations separate from the shorter access-token and verification lifetimes.
- The flow must leave the account without access until mailbox verification
  succeeds. Use Authentik's Email stage with a pending user and a subsequent
  guarded grant. If a preliminary user write is needed, it must grant no
  access. Do not retain the current automatic group assignment on a write
  that can occur before verification. Only an authenticated, verified account
  can claim an existing identity. Never auto-link accounts by email. For a
  new local account, preserve immediate access at successful completion.
- End standalone invitation enrollment with an Authentik Redirect stage to
  the fixed public welcome URL. Avoid a global redirect that would intercept
  PKCE, terminal device authorization, provider callbacks or administrator login.

## Registration, approval and notifications

Use a separate self-registration flow. Enforce the deployment's open/closed
policy on the flow itself and its link on the identification stage. Apply the
same admission rules to new social identities. Preserve existing logins and
keep the invitation flow closed to users without a valid invite.

| Transition | Authoritative result in Authentik | Mail and browser result |
|---|---|---|
| Applicant verifies email | Add the verified identity to a dedicated pending group without granting `bridge-users` | Notify reviewers, then show `/request-received` for standalone registration |
| Administrator approves | Grant `bridge-users` to the reviewed active user and clear pending membership | Notify that user of approval with a link to `/welcome` |
| Administrator declines | Clear pending membership without adding bridge access | Close the review item. Decline email policy remains open. |
| Administrator disables bridge access | Remove only `bridge-users` and retain unrelated memberships and account activation | Report the configured expiry bound for outstanding tokens |

Use stable Authentik user IDs and a fresh request reference for each review.
Record the request time and reference as managed, server-only attributes in
Authentik. Exclude them from self-service input and social profile mappings.
A request marker is never a grant. Read active status and effective membership
before and after a mutation. For direct access changes on the Users page use
`POST /api/v3/core/groups/{uuid}/add_user/` or the matching `remove_user/`
action with the selected user's `pk`. Never replace the user's groups. Check
inherited access before claiming a removal took effect. Require review of
pending users through the decision path so direct edits cannot bypass it.
Reject stale reviews and re-read after uncertain responses. If a grant succeeds
but pending removal fails, show the existing grant and reconcile the pending
flag before sending approval mail.
A retry must never turn a stale decline into revocation. A pending group must
have no inherited bridge or administrator rights. Whole-account disablement
remains authoritative. Existing tokens use the [expiry boundary](../../../../../docs/development/specifications/bridge-connectivity/authentication.md#normalized-verified-identity).

**Proposed notification integration.** Bind an Authentik notification rule to
verified completion of the managed registration flow. Select the reviewer
group and email transport. A blanket account-created rule would also notify
for invited accounts, unrelated users and unverified attempts. Emails link to
an authenticated review page. A GET never makes a decision.

For an approval or decline, the proposed path is a dedicated Authentik flow
entered from the selected portal request. Bind the target, operator and request
reference to a short-lived, single-use transaction. Show the named account on
an explicit final confirmation. Recheck the operator, active target, verified
address and pending request at submission. Reject an operator mismatch or a
changed request. Serialize competing decisions at the authority that applies
the transition. A page load, policy planning pass or repeated evaluation must
never change membership or send mail.

The decision flow owns the write. The portal re-reads the result without issuing
a second grant. On confirmed approval, a managed Authentik expression can use
`ak_send_email` with the verified applicant and a fixed template. A generic
group-change event can identify the group and actor without the applicant. Never assume that
actor is the applicant. Before selecting this mechanism, prove transaction
binding, concurrency, notification retries and access checks on the pinned
release. The expression helper alone provides no atomicity guarantee. If the
flow cannot guarantee those boundaries, review an alternative Authentik-native
trigger before shipping.

Keep mail status independent of authorization. Log the actor, action, safe
object reference, timestamp and outcome with controlled retention. Give the
operator a way to retry a notification without repeating a grant. Authentik
remains authoritative if the browser disconnects or a notification fails.
A durable invitation history and delivery tracking would require additional
state and remain design questions. The first release requires no separate
portal database.

## Mail workflows

| Message | Trigger and destination |
|---|---|
| Invitation | Authentik invitation email action to one intended recipient |
| Address verification | Email stage in the managed enrollment flow, using global settings |
| Review requested | Notification rule scoped to a verified pending request, with the administrator group as recipient |
| Access approved | Guarded decision workflow sends the applicant a getting-started link after the grant is confirmed |

Authentik selects the recipient from the verified workflow and delivers mail
through the [configured SMTP relay](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#mail-delivery).
The portal never accepts arbitrary mail bodies or sender credentials. A failed
notification does not roll back a recorded decision.

Upstream references cover [verification](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/email/),
[invitation enrollment](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/invitation/),
[notification rules](https://docs.goauthentik.io/sys-mgmt/events/notifications/)
and [custom messages](https://docs.goauthentik.io/sys-mgmt/events/notification_rule_expression_policies/).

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
