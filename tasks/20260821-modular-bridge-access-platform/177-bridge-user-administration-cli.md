# Bridge User Administration CLI

Provide an operator CLI for the common Authentik user, bridge-access and
invitation tasks in `bridge-elixir/docs/authentik-users.md`, using the existing
deployment settings. This handoff records requirements and technical details;
creation of the task does not authorize implementation.

## Requirements checklist

- [ ] **CLI-001** — An operator can target the single-server AWS deployment
  using the existing sourced settings and configured AWS identity. The CLI
  discovers its Authentik address and retrieves its administration credential
  privately, without requiring the operator to copy the API token into the
  settings file.
- [ ] **CLI-002** — The CLI supports listing regular users and their access
  state, creating regular accounts, setting/resetting passwords, granting and
  revoking bridge access, and activating/deactivating an account. Bridge
  access and whole-account activation are distinct operations; membership
  changes preserve unrelated groups.
- [ ] **CLI-003** — The CLI supports listing invitations, creating an expiring
  single-use invitation and returning its enrollment link, and withdrawing
  an unused invitation. Invitation enrollment uses the existing managed flow
  and its bridge-access grant.
- [ ] **CLI-004** — The CLI uses Authentik's public HTTPS administration API
  with normal certificate verification. API credentials and passwords stay
  out of shell arguments, ordinary logs and public configuration. Enrollment
  links are revealed only as intentional operator output.
- [ ] **CLI-005** — Operators can use the CLI without opening the Authentik
  administration UI or adding another server/container. Existing manual user
  administration, deployment helpers, bridge login and policy enforcement
  remain usable. This is an operator tool, not a new bridge relay endpoint or
  an agent-visible administration action.

Parent Task: tasks/20260821-modular-bridge-access-platform/000-main.md

Depends On:
tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md
for the deployed Authentik/application/group/invitation baseline and AWS
outputs. That baseline is available in commit `5ddea6ec`; pending social-login,
native-device and Ireland release work in 175 does not block this CLI.
Task 176 is not a dependency.

## Scope and ownership

This task owns the public operator CLI and its connection to Authentik for
self-hosted bridge administration. The primary audience is one operator
running a personal/friends deployment. The existing user-management manual is
the behavior reference, not a requirement to automate every diagnostic or
test listed on that page.

Initial administration can use the API token already provisioned with the
deployment. The restricted administrator and portal directions below are
later optional follow-ups, not completion requirements or prerequisites for
CLI-001 through CLI-005.

The parent requirement for operator user/access/invitation administration is
owned by this subtask. The decisive connection is the actual CLI reading AWS
deployment metadata/credentials and invoking the real Authentik API; resulting
accounts and permissions must work through the normal hosted login/bridge path.
Named decisive check: `bridge-admin-hosted-e2e` (to be implemented). Mocked
API responses alone cannot prove this connection.

## Open requirement questions and interface decisions

- **Requirement question:** should the first version also enable/disable
  self-registration and approve registered users through dedicated commands?
  Granting bridge membership is already included. Configuring registration
  flows and the login-page enrollment link is a broader operation.
  Recommendation: deliver user/access/invitation commands first, and decide
  registration configuration explicitly before implementing it.
- **Interface decision:** choose the installed/repository entry point and
  command names. `bridge-admin` below is illustrative, not an approved public
  command contract. A small deployment-aware CLI is the recommended direction.
- **Interface decision:** decide create-account defaults, including whether
  granting bridge access requires an explicit option/separate command, and
  how the operator selects accounts and invitation expiry. Do not infer
  undeclared mutation or deletion behavior from these examples.

- **Interface decision · invitation expiry:** The owner wants longer-lived
  unused enrollment links and will revisit the invitation flow during CLI
  work. The proposed configurable seven-day default awaits approval. Keep
  invitations single-use and withdrawable while unused, as specified by
  CLI-003. The bridge access-token lifetime is a separate setting.

## Supporting facts and existing evidence

- `bridge-elixir/deploy/aws-ec2-single-host/single-host.env.example` currently
  exports `BRIDGE_STACK_NAME`, `AWS_REGION`, `ALLOW_AWS_DEPLOY` and
  `BRIDGE_SINGLE_HOST_INSTANCE_TYPE`. The user's private copy is normally
  `$HOME/.config/crystal-lattice/single-host-bridge.env`.
- `bridge-elixir/deploy/aws-ec2-single-host/host.yaml` publishes
  `AuthentikUrl` and `AdminApiTokenSecretArn` on the runtime stack
  `${BRIDGE_STACK_NAME}-single-host`. The latter identifies a Secrets Manager
  secret, not the token value.
- The existing `deploy.sh admin-token` action retrieves that secret and
  intentionally prints it. Ordinary CLI administration should retrieve the
  value into memory without relying on the operator to run/re-export this
  secret-revealing command.
- `bridge-elixir/deploy/tests/authentik-accounts.py` already exercises public
  user creation, password setting, invitation creation/enrollment, group
  approval and real PKCE grants. It is a disposable test fixture, not a
  production administration tool. Its synthetic-account group replacement
  and manifest cleanup must not become arbitrary real-user behavior.
- `packages/frontend-sdk/src/integration/__tests__/bridge.aws-auth.e2e.integration.test.ts`
  and `bridge-elixir/deploy/tests/hosted_auth_aws.py` provide the real AWS,
  Chromium, CLI and SDK boundary used by the current deployment acceptance.
- The managed bridge policy requires an active account with `bridge-users`
  membership. The invitation flow
  `crystal-bridge-invitation-enrollment` creates that membership.
  Ordinary bridge access does not confer Authentik administration privileges.
- Current access tokens last ten minutes. Removing membership/deactivating
  an account must retain the documented expiry-based revocation semantics;
  the CLI cannot promise immediate disconnection.

- The successful Stage D owner enrollment invitation used an explicit 24-hour
  expiry. The pinned API accepts an `expires` timestamp and a slug-style
  `name`. Creation with a space-containing name or an `expiring` field was
  rejected during Stage D preparation.

## Technical connection details

The proposed initial connection uses existing AWS deployment metadata:

1. The operator sources the settings file. Read `BRIDGE_STACK_NAME` and
   `AWS_REGION` from that environment. Use the normal AWS credential chain;
   the operator may select an already configured named profile with
   `AWS_PROFILE`. Adding a profile name to the file selects credentials,
   not permissions.
2. Call CloudFormation `DescribeStacks` for
   `${BRIDGE_STACK_NAME}-single-host`. Read `AuthentikUrl` and
   `AdminApiTokenSecretArn` from the returned outputs.
3. Call Secrets Manager `GetSecretValue` for that exact ARN and obtain the
   `SecretString` privately in the CLI process.
4. Call Authentik directly at its public HTTPS API base, currently
   `${AuthentikUrl}/api/v3/`, using `Authorization: Bearer <API token>`.
   Construct paths relative to the configured Authentik base address, rather
   than assuming that a future administrator portal URL is the API origin.
5. Resolve user IDs, the `bridge-users` group ID and invitation flow ID through
   the API, then invoke the requested administration operation.

The CLI does not need to connect through the bridge proxy, register a local
server, pair, SSH into EC2 or run SSM host commands. A normal user's bridge
OIDC access token is not the administration credential.

At the AWS boundary, the operator needs `cloudformation:DescribeStacks` for
the target stack and `secretsmanager:GetSecretValue` for its administration
secret. A customer-managed KMS key would additionally need the appropriate
decrypt permission; the current template uses the default secret encryption.
At the Authentik boundary, the token's principal needs the API permissions
for the requested operations. `ALLOW_AWS_DEPLOY=1` is an infrastructure-helper
gate, not an Authentik authorization grant.

The existing AWS CLI can be invoked with structured argument arrays, or an
AWS SDK can perform the lookups. Keep secret-bearing subprocess output out
of exception/log dumps. An implementation should account for the existing
deployment prerequisites before adding a new SDK dependency.

Relevant API surfaces already used or applicable to the managed deployment:

| Purpose | Public API surface |
|---|---|
| Find/create users | `/api/v3/core/users/` |
| Set a user's password | `/api/v3/core/users/{id}/set_password/` |
| Activate/deactivate an account | Update `is_active` on `/api/v3/core/users/{id}/` |
| Resolve bridge group and change membership | `/api/v3/core/groups/` and its membership actions |
| Resolve enrollment flow | `/api/v3/flows/instances/`, using the managed invitation slug |
| List/create/withdraw invitations | `/api/v3/stages/invitation/invitations/` and the selected invitation resource |

Confirm the membership-action and invitation schemas against the pinned
Authentik version before implementation. Prefer targeted membership actions
over replacing all of a user's groups.

Passwords should be read with a hidden prompt or a deliberate protected input
mechanism, rather than a `--password` value in shell history. Invitation
creation produces the enrollment link for operator sharing; automatic email
delivery is not required.

Illustrative usage only:

```bash
source "$HOME/.config/crystal-lattice/single-host-bridge.env"
bridge-admin users list
bridge-admin users create alice --grant-access
bridge-admin users set-password alice
bridge-admin access grant alice
bridge-admin access revoke alice
bridge-admin users deactivate alice
bridge-admin invites create --expires 7d
bridge-admin invites list
bridge-admin invites revoke INVITATION_ID
```

Keep the administration client/domain operations separate from command parsing
so another interface could reuse them later. No portal implementation or
special restricted-user bootstrap is required for the initial CLI.

## Later optional follow-up directions

These are owner-requested directions to retain for later consideration.
They do not expand the CLI completion checklist above.

### Restricted administrator creation

Add a way to create a login-capable, least-privilege administrator who can
perform only the selected CLI operations and has no full Authentik
administrator/superuser privilege. An equivalently scoped service account
may support automation, but does not replace the requested human account.

Determine the required Authentik permissions and target-object boundaries,
including pending bridge accounts, bridge membership and invitations.
Demonstrate both permitted operations and denial of unrelated administration;
hiding commands in the CLI is not a permissions boundary. Keep this management
role distinct from ordinary `bridge-users` membership.

Any restricted API credential needs its own protected secret reference.
Do not silently replace the deployment's bootstrap/superuser credential.
The exact role, account bootstrap and credential lifecycle remain later design
decisions.

### Minimal administrator web portal and URL layout

Provide a minimal web portal where the restricted administrator can perform
the same operations as the CLI. The portal becomes the normal administrator
entry point at the main/root address. Authentik has a different URL and does
not occupy that root entry point; direct Authentik administration is an
optional route for additional superuser diagnosis.

Authentik remains the underlying identity/API service. A portal should reuse
the administration operations and enforce the restricted administrator's
permissions on its backend. Credentials must not be embedded in browser
assets or exposed to ordinary bridge users.

Later material decisions include:

- The exact URL arrangement: separate Authentik hostname, a non-root base
  path, or separation of the diagnostic administration URL from the API/OIDC
  address. Preserve the owner's requested portal-first entry point.
- Keep the portal address and actual `AuthentikUrl`/API address distinct in
  configuration and deployment outputs. Decide portal authentication/session
  handling and the shared CLI/portal authorization boundary.
- Evaluate effects on public issuer/discovery URLs, callback registrations,
  existing credentials, TLS routing, deployment outputs and client login.
  Plan migration before changing an existing installation's addresses.
- If sharing the current EC2 host, re-evaluate memory and deployment
  acceptance for the additional web component; the existing four-container
  acceptance does not qualify a portal.