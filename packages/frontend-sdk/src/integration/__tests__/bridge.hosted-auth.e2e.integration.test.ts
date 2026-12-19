import { readFileSync } from 'node:fs';

import { describe, it } from 'vitest';

import { verifyHostedBridgeAccounts } from '../hostedBridgeAccounts';
import { startBackendServer } from '../harness';

const enabled = process.env.BRIDGE_HOSTED_AUTH_E2E === '1';

describe.runIf(enabled)('hosted Authentik bridge public path', () => {
  it('registers, discovers and proxies only for the owning real account', async () => {
    const bridgeUrl = process.env.BRIDGE_E2E_URL;
    const tokenFile = process.env.BRIDGE_HOSTED_AUTH_TOKEN_FILE;
    if (!bridgeUrl?.startsWith('wss://') || !tokenFile) {
      throw new Error('Provide the public WSS URL and private Authentik token file');
    }
    const tokens = JSON.parse(readFileSync(tokenFile, 'utf8'));
    const ownerToken: string = tokens.owner.access_token;
    const serverId = `hosted-auth-${Date.now()}`;
    const backend = await startBackendServer({
      env: {
        BRIDGE_E2E_URL: bridgeUrl,
        BRIDGE_E2E_ACCESS_TOKEN: ownerToken,
      },
      config: {
        providers: { test_provider: { provider: 'deterministic_stream', model: 'test-model' } },
        plugins: ['plugins.deterministic_stream_provider.DeterministicStreamProvider'],
        agents: { default: { provider: 'test_provider' } },
      },
      bridge: {
        url: bridgeUrl,
        serverId,
        displayName: 'Hosted Authentik Acceptance Server',
      },
    });
    try {
      await verifyHostedBridgeAccounts(
        bridgeUrl,
        serverId,
        tokenFile,
        undefined,
        process.env.BRIDGE_HOSTED_AUTH_TRANSFERS === '1',
      );
    } finally {
      await backend.stop();
    }
  }, 120_000);
});