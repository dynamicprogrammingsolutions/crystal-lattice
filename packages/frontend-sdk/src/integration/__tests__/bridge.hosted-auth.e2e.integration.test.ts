import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { HttpBridgeTransport } from '../../transport/httpBridgeTransport';
import { startBackendServer, waitForAsync } from '../harness';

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
    const otherToken: string = tokens.other.access_token;
    const ownerClaims = JSON.parse(Buffer.from(ownerToken.split('.')[1], 'base64url').toString());
    const otherClaims = JSON.parse(Buffer.from(otherToken.split('.')[1], 'base64url').toString());
    expect(ownerClaims.sub).not.toBe(otherClaims.sub);
    expect(ownerClaims.exp).toBeGreaterThan(Date.now() / 1000 + 60);
    expect(otherClaims.exp).toBeGreaterThan(Date.now() / 1000 + 60);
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
    const owner = new HttpBridgeTransport({
      bridgeUrl,
      accessTokenProvider: async () => ownerToken,
    });
    const other = new HttpBridgeTransport({
      bridgeUrl,
      accessTokenProvider: async () => otherToken,
    });
    try {
      await owner.connect();
      const descriptor = owner.getAuthenticationDescriptor();
      expect(descriptor?.pairing.mode).toBe('disabled');
      if (descriptor?.authentication.mode !== 'oidc') {
        throw new Error('The deployment did not advertise OIDC');
      }
      expect(descriptor.authentication.issuer).toBe(ownerClaims.iss);
      await waitForAsync(
        async () => (await owner.listServers()).some(server => server.server_id === serverId),
        { timeoutMs: 30_000, intervalMs: 250 },
      );
      await owner.authorizeServer(serverId);
      const hello = await owner.request<any>({ method: 'GET', path: '/api/hello' });
      expect(hello.status).toBe(200);
      expect(hello.data.message).toMatch(/Hello from Bonjour Server!/);
      await other.connect();
      expect((await other.listServers()).some(server => server.server_id === serverId)).toBe(false);
      await expect(other.authorizeServer(serverId)).rejects.toThrow('account_mismatch');
    } finally {
      owner.disconnect();
      other.disconnect();
      await backend.stop();
    }
  }, 120_000);
});