import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { expect } from 'vitest';
import { HttpBridgeTransport } from '../transport/httpBridgeTransport';
import { waitForAsync } from './harness';

export async function verifyHostedBridgeAccounts(
  bridgeUrl: string,
  serverId: string,
  tokenFile: string,
  issuer?: string,
  exerciseLargePayload = false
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
    if (exerciseLargePayload) {
      const payload = '0123456789abcdef'.repeat(131072);
      const digest = (value: string) => createHash('sha256').update(value).digest('hex');
      const uploaded = await owner.request<any>({
        method: 'PUT',
        path: '/api/data',
        body: { sizing_payload: payload },
      });
      expect(uploaded.status).toBe(200);
      expect(digest(uploaded.data.updated.sizing_payload)).toBe(digest(payload));
      const responses = await Promise.all(
        Array.from({ length: 8 }, () => owner.request<any>({ method: 'GET', path: '/api/data' }))
      );
      for (const response of responses) {
        expect(response.status).toBe(200);
        expect(digest(response.data.data.sizing_payload)).toBe(digest(payload));
      }
    }
    await other.connect();
    expect((await other.listServers()).some((row) => row.server_id === serverId)).toBe(false);
    await expect(other.authorizeServer(serverId)).rejects.toThrow('account_mismatch');
  } finally {
    owner.disconnect();
    other.disconnect();
  }
}
