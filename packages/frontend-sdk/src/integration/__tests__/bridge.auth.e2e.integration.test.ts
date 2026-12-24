import { spawn, type ChildProcess } from 'node:child_process';
import { createServer, type Server } from 'node:http';
import { generateKeyPairSync, sign } from 'node:crypto';
import path from 'node:path';

import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { HttpBridgeTransport } from '../../transport/httpBridgeTransport';
import {
  findRepoRoot,
  getFreePort,
  startBackendServer,
  waitForAsync,
} from '../harness';

const TEST_TIMEOUT_MS = 120_000;

function base64urlJson(value: Record<string, unknown>): string {
  return Buffer.from(JSON.stringify(value)).toString('base64url');
}

describe('authenticated bridge production path', () => {
  const stops: Array<() => Promise<void>> = [];
  let issuerServer: Server;
  let bridgeProcess: ChildProcess;
  let bridgeUrl: string;
  let issuer: string;
  let signToken: (subject: string) => string;

  beforeAll(async () => {
    const { privateKey, publicKey } = generateKeyPairSync('rsa', {
      modulusLength: 2048,
    });
    const publicJwk = publicKey.export({ format: 'jwk' }) as Record<
      string,
      unknown
    >;
    publicJwk.kid = 'integration-key';
    publicJwk.alg = 'RS256';
    publicJwk.use = 'sig';

    const issuerPort = await getFreePort();
    issuer = `http://127.0.0.1:${issuerPort}/issuer/`;
    issuerServer = createServer((request, response) => {
      response.setHeader('content-type', 'application/json');
      if (request.url === '/issuer/.well-known/openid-configuration') {
        response.end(
          JSON.stringify({
            issuer,
            jwks_uri: `http://127.0.0.1:${issuerPort}/jwks`,
          }),
        );
        return;
      }
      if (request.url === '/jwks') {
        response.end(JSON.stringify({ keys: [publicJwk] }));
        return;
      }
      response.statusCode = 404;
      response.end(JSON.stringify({ error: 'not_found' }));
    });
    await new Promise<void>((resolve) =>
      issuerServer.listen(issuerPort, '127.0.0.1', resolve),
    );
    stops.push(
      async () =>
        await new Promise<void>((resolve) =>
          issuerServer.close(() => resolve()),
        ),
    );

    signToken = (subject: string) => {
      const now = Math.floor(Date.now() / 1000);
      const header = base64urlJson({
        alg: 'RS256',
        kid: 'integration-key',
        typ: 'JWT',
      });
      const payload = base64urlJson({
        iss: issuer,
        aud: 'bridge-api',
        sub: subject,
        iat: now,
        exp: now + 600,
      });
      const signingInput = `${header}.${payload}`;
      const signature = sign(
        'RSA-SHA256',
        Buffer.from(signingInput),
        privateKey,
      ).toString('base64url');
      return `${signingInput}.${signature}`;
    };

    const bridgePort = await getFreePort();
    bridgeUrl = `ws://127.0.0.1:${bridgePort}/ws/websocket`;
    const repoRoot = findRepoRoot(process.cwd());
    bridgeProcess = spawn('mix', ['run', '--no-halt'], {
      cwd: path.join(repoRoot, 'bridge-elixir'),
      stdio: ['ignore', 'pipe', 'pipe'],
      env: {
        ...process.env,
        MIX_ENV: 'dev',
        PORT: String(bridgePort),
        BRIDGE_CLUSTER_STRATEGY: 'none',
        BRIDGE_AUTH_MODE: 'oidc',
        BRIDGE_PAIRING_MODE: 'disabled',
        BRIDGE_OIDC_ISSUER: issuer,
        BRIDGE_OIDC_CLIENT_ID: 'public-client',
        BRIDGE_OIDC_AUDIENCE: 'bridge-api',
        BRIDGE_OIDC_ALLOWED_ALGORITHMS: 'RS256',
        BRIDGE_TOKEN_SECRET: 'authenticated-integration-signing-secret',
      },
    });
    const bridgeOutput: string[] = [];
    bridgeProcess.stdout?.on('data', (chunk) => bridgeOutput.push(String(chunk)));
    bridgeProcess.stderr?.on('data', (chunk) => bridgeOutput.push(String(chunk)));
    await waitForAsync(
      async () => {
        if (bridgeProcess.exitCode !== null) {
          throw new Error(
            `Bridge exited before readiness:\n${bridgeOutput.join('')}`,
          );
        }
        try {
          return (
            await fetch(`http://127.0.0.1:${bridgePort}/health`)
          ).ok;
        } catch {
          return false;
        }
      },
      { timeoutMs: 30_000, intervalMs: 100 },
    );
    stops.push(async () => {
      if (bridgeProcess.exitCode === null) {
        bridgeProcess.kill('SIGTERM');
        await new Promise<void>((resolve) => {
          const timeout = setTimeout(() => {
            bridgeProcess.kill('SIGKILL');
            resolve();
          }, 2_000);
          bridgeProcess.once('exit', () => {
            clearTimeout(timeout);
            resolve();
          });
        });
      }
    });
  }, TEST_TIMEOUT_MS);

  afterAll(async () => {
    for (const stop of stops.reverse()) {
      await stop();
    }
  });

  it(
    'authenticates Python registration and SDK discovery/proxy by subject without pairing code',
    async () => {
      const ownerToken = signToken('account-a');
      const serverId = `authenticated-server-${Date.now()}`;
      const backend = await startBackendServer({
        config: {
          providers: {
            test_provider: {
              provider: 'deterministic_stream',
              model: 'test-model',
            },
          },
          plugins: [
            'plugins.deterministic_stream_provider.DeterministicStreamProvider',
          ],
          agents: { default: { provider: 'test_provider' } },
        },
        bridge: {
          url: bridgeUrl,
          serverId,
          displayName: 'Authenticated Integration Server',
          accessToken: ownerToken,
        },
      });
      stops.push(backend.stop);

      const owner = new HttpBridgeTransport({
        bridgeUrl,
        accessTokenProvider: async () => ownerToken,
      });
      await owner.connect();
      expect(owner.getAuthenticationDescriptor()?.pairing.mode).toBe(
        'disabled',
      );
      await waitForAsync(
        async () =>
          (await owner.listServers()).some(
            (server) => server.server_id === serverId,
          ),
        { timeoutMs: 30_000, intervalMs: 100 },
      );
      await owner.authorizeServer(serverId);
      const hello = await owner.request<any>({
        method: 'GET',
        path: '/api/hello',
      });
      expect(hello.status).toBe(200);
      expect(hello.data.message).toMatch(/Hello from Bonjour Server!/);

      // Reopen the same saved connection under another login, then restore
      // its owner without replacing the pairing or registering again.
      let current = signToken('account-b');
      const saved = new HttpBridgeTransport({
        bridgeUrl, serverId, pairingToken: owner.getPairingToken(),
        accessTokenProvider: async () => current,
      });
      try {
        await expect(saved.connect()).rejects.toThrow('account_mismatch');
        current = ownerToken;
        await saved.connect();
        expect((await saved.request({method: 'GET', path: '/api/hello'})).status).toBe(200);
      } finally {
        saved.disconnect();
      }

      const other = new HttpBridgeTransport({
        bridgeUrl,
        accessTokenProvider: async () => signToken('account-b'),
      });
      await other.connect();
      expect(await other.listServers()).toEqual([]);
      await expect(other.authorizeServer(serverId)).rejects.toThrow(
        'account_mismatch',
      );
    },
    TEST_TIMEOUT_MS,
  );
});