# Android login acceptance

Verify the production browser and return paths on a physical Android device
for Crystal Lattice bridge accounts, Codex and Anthropic. The owner delegated
Android acceptance here on December 14, 2026. This is a separate handoff.

## Requirements checklist

- [ ] **Android bridge** — Complete local-account login before connecting,
  native return, account-scoped discovery and session access. Verify logout,
  fresh sign-in, reuse confirmation, account switching and expiry recovery.
  Check independent profiles, settings persistence, account menu, notifications
  with login follow-up, and Log in and New session on both pinnable action bars.
- [ ] **Android social login** — Verify the hosted Apple and Google choices,
  browser return and access control for approved and unauthorized accounts.
- [ ] **Android Codex** — Complete real ChatGPT browser sign-in from an
  applicable session, return to that session and confirm the intended server
  can use the authorized account.
- [ ] **Android Anthropic** — Complete real Claude browser sign-in from an
  applicable session, return to that session and confirm the intended server
  can use the authorized account.

Parent Task: tasks/20260821-modular-bridge-access-platform/000-main.md

Depends On: tasks/20260821-modular-bridge-access-platform/175-hosted-demo-and-invited-tester-release.md
for the already deployed bridge and for step 12.5 **only for social login**.
The local-account, Codex and Anthropic checks can proceed independently.
Android acceptance does not gate 175. No Android outcome is claimed yet.

## Supporting details

Use an installed production-path build, Android Custom Tabs, the real
provider and the intended connected server. Start the bridge checks from
Home on a signed-out device. Confirm that each card and Sessions action
uses the selected bridge, unpinned actions remain in **…** and both layouts
survive relaunch. Check that the signed-in account sees only its connected
servers and that pairing follows the advertised policy. Fresh credentials
return directly. A reused browser session asks to continue as the named
account, including the same account. Verify a switch and a canceled attempt.

For each provider use its browser action, switch away for password or MFA,
return, then verify the signed-in account and a normal authenticated operation.
Exercise cancel and retry without replacing the prior credential or delivering
a callback to the wrong server. Keep device details, app revision, browser,
provider and per-case outcomes. Omit callback URLs, credentials and user data.

[Mobile browser integration](../../mobile/crystal-lattice-control-rn/docs/development/session-browser-auth.md)
documents the production receiver and deterministic tests. Codex uses
`localhost` on 1455 or 1457 at `/auth/callback`. Anthropic uses 53692 at
`/callback`. Existing emulator, fixture, iOS and macOS results do not establish
physical Android acceptance. Each checkbox needs separate human evidence.
