# Terminal/Server Login And Ownership

Let a user authenticate a local Crystal Lattice server, claim its stable server
ID, and maintain revocable account-bound credentials for hosted-style bridge
registration.

## Requirements checklist

### Functional requirements

- [ ] **P1** — The terminal supports browser/device-code login suitable for
  interactive and headless environments.
- [ ] **P1** — A stable server ID can be claimed by one product account under
  explicit conflict and transfer rules.
- [ ] **P1** — Claimed servers use securely stored, revocable, role-scoped
  credentials to obtain short-lived bridge registration and reconnect grants.
- [ ] **P1** — Logout, unclaim, account deletion, credential revocation, server
  replacement, and ownership transfer have explicit behavior.
- [ ] **P2** — CLI errors distinguish authentication, ownership, entitlement,
  provider, and bridge failures.

### Non-functional requirements

- [ ] **P1** — Server credentials and grants are excluded from ordinary logs,
  diagnostics, and non-secret profile data.

Parent Task: `tasks/20260821-modular-bridge-access-platform/000-main.md`

Depends On:

- `tasks/20260821-modular-bridge-access-platform/080-authentik-client-identity-and-account-linking-contracts.md`
- `tasks/20260821-modular-bridge-access-platform/140-hosted-access-grant-enforcement.md`

## Revised ownership boundary — November 12, 2026

`tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md`
owns initial terminal/server Authentik login, private credential refresh,
authenticated active registration, and desktop-triggered server login. It does
not depend on this task.

This task retains durable server claims, explicit ownership persistence,
unclaim/transfer/replacement rules, dedicated role-scoped server credentials,
and account-deletion/transfer recovery. It should credit reusable login and
bridge registration foundations from 175 after evidence exists.

## Required reading

- `application/python/agent_terminal_app/bridge_client.py`
- Project profile and CLI configuration code
- Authentik client contracts from Task 080
- Server ownership/access-grant contracts

## Execution plan

Status: Draft

Build on the initial login and authenticated registration delivered by 175.
Add durable claim/unclaim/transfer commands, persist revocable role-scoped
server credentials distinct from the user's interactive login, refresh
short-lived registration grants, and enforce ownership conflict/recovery over
the active transport/control protocol.

Static-token and local bridge modes continue to work without account login and
remain part of regression verification.

### Implementation decisions and open questions

- Device authorization is the default headless flow.
- A server never stores the user's mobile refresh token.
- Ownership transfer requires explicit authenticated confirmation; silent
  takeover by server ID is prohibited.

### Documentation

- Document login, claim, status, logout/unclaim, headless use, secure storage,
  recovery, and local/static-token alternatives.

### Task checklist

- [ ] Verify and credit login/status/logout and authenticated registration from
  175.
- [ ] Add claim/unclaim/transfer/replacement CLI operations.
- [ ] Add server credential storage and refresh.
- [ ] Authenticate bridge registration and reconnect.
- [ ] Add ownership conflict/transfer handling.
- [ ] Add revocation/deletion behavior.
- [ ] Add tests and user/development documentation.

### Requirement verification

- Claim and reconnect one server under one account.
- Reject wrong-account takeover.
- Revoke credentials and verify reconnect fails.
- Exercise headless device flow and browser cancellation.
- Verify local/static-token modes remain account-independent.
