import { execFile } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { promisify } from 'node:util';
import { describe, it } from 'vitest';

import { verifyHostedBridgeAccounts } from '../hostedBridgeAccounts';
import { findRepoRoot, startBackendViaCLI } from '../harness';

const exec = promisify(execFile);
const scripts = path.join(findRepoRoot(process.cwd()), 'bridge-elixir/deploy/tests');

async function python(script: string, ...args: string[]) {
  await exec(process.env.PYTHON || 'python3', [path.join(scripts, script), ...args], {
    timeout: 180_000,
  });
}

describe.runIf(process.env.BRIDGE_REMOTE_AUTH_E2E === '1')('remote hosted bridge login', () => {
  it('uses browser/terminal login and real SDK proxying, cleaning up only its accounts', async () => {
    const directory = process.env.BRIDGE_HOSTED_AUTH_DIR;
    const base = process.env.AUTHENTIK_E2E_URL;
    const bridge = process.env.BRIDGE_E2E_URL;
    const restart = process.env.BRIDGE_REMOTE_AUTH_RESTART_SCRIPT;
    if (!directory || !base?.startsWith('https://') || !bridge?.startsWith('wss://') || !restart) {
      throw new Error('Provide private fixture directory, HTTPS/WSS URLs and a reviewed project-restart script');
    }
    const accounts = path.join(directory, 'accounts');
    const args = [
      '--url', base, '--admin-token-file', path.join(directory, 'admin-token'),
      '--directory', accounts,
    ];
    try {
      await python('authentik_browser.py', 'admin');
      await python('authentik-accounts.py', 'prepare', '--browser', ...args);
      await python('authentik_browser.py', 'terminal');
      const serverId = `remote-cli-${Date.now()}`;
      const server = await startBackendViaCLI({
        serverId, workspace: path.join(directory, 'workspace'),
      });
      try {
        const tokens = path.join(accounts, 'tokens.json');
        await verifyHostedBridgeAccounts(bridge, serverId, tokens, process.env.BRIDGE_OIDC_ISSUER, true);
        await exec('bash', [restart], { timeout: 240_000 });
        await python('authentik-accounts.py', 'refresh', ...args);
        await verifyHostedBridgeAccounts(bridge, serverId, tokens, process.env.BRIDGE_OIDC_ISSUER, true);
      } finally {
        await server.stop();
      }
    } finally {
      if (existsSync(path.join(accounts, 'accounts.json'))) {
        await python('authentik-accounts.py', 'cleanup', ...args);
      }
    }
  }, 15 * 60_000);
});