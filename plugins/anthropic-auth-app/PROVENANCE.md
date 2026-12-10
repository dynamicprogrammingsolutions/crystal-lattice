# Provenance

The Anthropic OAuth protocol behavior in this package was translated from the
MIT-licensed local `pi` checkout at revision
`e44d75c20a51142abc056c243b13c1d7bb4be687`, principally:

- `packages/ai/src/auth/oauth/anthropic.ts`;
- `packages/ai/src/api/anthropic-messages.ts`;
- `packages/ai/test/anthropic-oauth.test.ts`;
- `packages/ai/test/anthropic-auth-token.test.ts`.

The local MIT-licensed `opencode-app` checkout at revision `1c7c0333` was
inspected as corroborating evidence that the product advertises Claude Pro/Max
support. That checkout did not expose the same concrete in-tree Anthropic
OAuth implementation and is not a source for this package's protocol code.

Crystal Lattice deliberately differs from the `pi` flow in two security
details:

- OAuth state and PKCE verifier are independent random values;
- manual completion requires state-bearing input and rejects a bare code.

No third-party source files are vendored in this package.