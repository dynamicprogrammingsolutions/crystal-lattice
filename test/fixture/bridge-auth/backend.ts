import { execFile } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { promisify } from 'node:util';
import { HttpBridgeTransport } from '../../../packages/frontend-sdk/src';
import { findRepoRoot } from '../../../packages/frontend-sdk/src/integration/harness';

const execute = promisify(execFile);

export async function startBridgeAuthFixture(options: { tls?: boolean } = {}) {
  const root = findRepoRoot(process.cwd());
  const python = process.env.PYTHON || path.join(root, '.venv/bin/python');
  const script = path.join(root, 'test/fixture/bridge-auth/fixture.py');
  const external = process.env.BRIDGE_AUTH_FIXTURE_DIR;
  const directory = external || path.join(
    fs.mkdtempSync(path.join(os.tmpdir(), 'cl-native-bridge-auth-')), 'fixture',
  );
  const command = async (action: string) => {
    const result = await execute(python, [
      script, action, '--directory', directory, ...(action === 'start' && options.tls ? ['--tls'] : []),
    ], {
      cwd: root, timeout: 600_000, maxBuffer: 1024 * 1024,
    });
    return result.stdout.trim();
  };
  if (!external) await command('start');
  const record = JSON.parse(fs.readFileSync(path.join(directory, 'fixture.json'), 'utf8'));
  const transport = new HttpBridgeTransport({
    bridgeUrl: record.bridgeUrl,
    accessTokenProvider: async () => {
      const credential = JSON.parse(fs.readFileSync(record.credential, 'utf8'));
      return credential.access_token;
    },
  });
  return {
    directory, record, python, script, command,
    async verifyProxy() {
      await transport.connect();
      const servers = await transport.listServers();
      if (!servers.some(server => server.server_id === record.serverId)) {
        throw new Error('The saved login did not restore account-filtered server discovery');
      }
      await transport.authorizeServer(record.serverId);
      const response = await transport.request({ method: 'GET', path: '/api/hello' });
      if (response.status !== 200) throw new Error('Production SDK proxy failed');
    },
    async stop() {
      transport.disconnect();
      if (!external) await command('stop');
    },
  };
}

export async function startBridgeAuthControl(
  fixture: Awaited<ReturnType<typeof startBridgeAuthFixture>>,
) {
  const key = randomBytes(24).toString('hex');
  const actions = new Set(['expire-offline', 'recover', 'expire-provider', 'recover-provider', 'restart', 'wait-for-sign-in-required', 'wait-for-registration', 'lose-server-grant', 'revoke-mobile-grants', 'verify-proxy']);
  const handler: http.RequestListener = async (request, response) => {
    response.setHeader('content-type', 'application/json');
    response.setHeader('connection', 'close');
    const action = request.url?.slice(1) ?? '';
    if (request.headers['x-fixture-key'] !== key) {
      response.writeHead(403).end('{}');
      return;
    }
    if (request.method === 'GET' && action === 'accounts/primary') {
      try {
        response.end(fs.readFileSync(path.join(fixture.directory, 'accounts/owner-login.json')));
      } catch {
        response.writeHead(500).end('{}');
      }
      return;
    }
    if (request.method === 'GET' && action === 'accounts') {
      try {
        response.end(JSON.stringify({
          primary: JSON.parse(fs.readFileSync(path.join(fixture.directory, 'accounts/owner-login.json'), 'utf8')),
          secondary: JSON.parse(fs.readFileSync(path.join(fixture.directory, 'secondary/accounts/owner-login.json'), 'utf8')),
        }));
      } catch {
        response.writeHead(500).end('{}');
      }
      return;
    }
    if (request.method !== 'POST' || !actions.has(action)) {
      response.writeHead(403).end('{}');
      return;
    }
    try {
      if (action === 'verify-proxy') await fixture.verifyProxy();
      else await fixture.command(action);
      response.end('{"ok":true}');
    } catch {
      response.writeHead(500).end('{"ok":false}');
    }
  };
  const certificateDirectory = fixture.record.caCertificate
    ? path.dirname(fixture.record.caCertificate) : null;
  const server = certificateDirectory ? https.createServer({
    key: fs.readFileSync(path.join(certificateDirectory, 'server.key')),
    cert: fs.readFileSync(path.join(certificateDirectory, 'server.pem')),
  }, handler) : http.createServer(handler);
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  return {
    url: `${certificateDirectory ? 'https' : 'http'}://127.0.0.1:${(server.address() as AddressInfo).port}`,
    key,
    close: () => new Promise<void>((resolve, reject) =>
      server.close(error => error ? reject(error) : resolve())),
  };
}