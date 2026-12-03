import { readFileSync } from 'node:fs';
import { expect } from 'vitest';
import { HttpBridgeTransport } from '../transport/httpBridgeTransport';
import { waitForAsync } from './harness';

export async function verifyHostedBridgeAccounts(
  bridgeUrl: string,
  serverId: string,
  tokenFile: string,
  issuer?: string
) {
  const grants = JSON.parse(readFileSync(tokenFile, 'utf8'));
  const claimsFor = (account: string) =>
    JSON.parse(Buffer.from(grants[account].access_token.split('.')[1], 'base64url').toString());
  const ownerClaims = claimsFor('owner');
  const otherClaims = claimsFor('other');
  expect(ownerClaims.sub).not.toBe(otherClaims.sub);
  for (const claims of [ownerClaims, otherClaims]) {
    expect(claims.exp).toBeGreaterThan(Date.now() / 1000 + 60);
    expect(claims.iss).toBe(issuer ?? ownerClaims.iss);
  }
  const clientFor = (account: string) =>
    new HttpBridgeTransport({
      bridgeUrl,
      accessTokenProvider: async () => grants[account].access_token,
    });
  const owner = clientFor('owner');
  const other = clientFor('other');
  try {
    await owner.connect();
    const descriptor = owner.getAuthenticationDescriptor();
    expect(descriptor?.authentication).toMatchObject({ mode: 'oidc', issuer: ownerClaims.iss });
    expect(descriptor?.pairing.mode).toBe('disabled');
    await waitForAsync(
      async () => (await owner.listServers()).some((row) => row.server_id === serverId),
      { timeoutMs: 120_000, intervalMs: 500 }
    );
    await owner.authorizeServer(serverId);
    expect(await owner.request({ method: 'GET', path: '/api/hello' })).toMatchObject({
      status: 200,
      data: { message: 'Hello from Bonjour Server!' },
    });
    await other.connect();
    expect((await other.listServers()).some((row) => row.server_id === serverId)).toBe(false);
    await expect(other.authorizeServer(serverId)).rejects.toThrow('account_mismatch');
  } finally {
    owner.disconnect();
    other.disconnect();
  }
}
