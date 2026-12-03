import { execFile } from 'node:child_process';
import path from 'node:path';
import { promisify } from 'node:util';
import { describe, it } from 'vitest';

import { verifyHostedBridgeAccounts } from '../hostedBridgeAccounts';
import { findRepoRoot, startBackendViaCLI } from '../harness';

const exec = promisify(execFile);
const root = findRepoRoot(process.cwd());
const scripts = path.join(root, 'bridge-elixir', 'deploy', 'tests');

async function python(script: string, ...args: string[]) {
  const { stdout } = await exec(
    process.env.PYTHON || 'python3',
    [path.join(scripts, script), ...args],
    {
      timeout: 12 * 60_000,
    }
  );
  return stdout;
}

describe.runIf(process.env.RUN_AWS_BRIDGE_TESTS === '1')(
  'fresh hosted Authentik and EC2 bridge',
  () => {
    it(
      'logs in through CloudFront, registers the CLI server and reconnects only its owner after reboot',
      async () => {
        const directory = process.env.BRIDGE_HOSTED_AUTH_DIR;
        const base = process.env.AUTHENTIK_E2E_URL;
        const bridge = process.env.BRIDGE_E2E_URL;
        if (!directory || !base?.startsWith('https://') || !bridge?.startsWith('wss://')) {
          throw new Error('Run integration:bridge:aws:auth to provision the fixture');
        }
        const accounts = path.join(directory, 'accounts');
        const accountArgs = [
          '--url',
          base,
          '--admin-token-file',
          path.join(directory, 'admin-token'),
          '--directory',
          accounts,
        ];
        await python('authentik_browser.py', 'admin');
        await python('authentik-accounts.py', 'prepare', '--browser', ...accountArgs);
        await python('authentik_browser.py', 'terminal');
        const serverId = `authenticated-cli-${Date.now()}`;
        const server = await startBackendViaCLI({
          serverId,
          workspace: path.join(directory, 'workspace'),
        });
        try {
          const tokenFile = path.join(accounts, 'tokens.json');
          await verifyHostedBridgeAccounts(
            bridge,
            serverId,
            tokenFile,
            process.env.BRIDGE_OIDC_ISSUER,
            process.env.BRIDGE_HOSTED_AUTH_LAYOUT === 'single-host'
          );
          if (process.env.BRIDGE_HOSTED_AUTH_LAYOUT === 'single-host') {
            console.log(
              'Combined host before reboot:',
              JSON.parse(await python('hosted_auth_aws.py', '--inspect-host'))
            );
          }
          await python('hosted_auth_aws.py', '--reboot');
          await python('authentik-accounts.py', 'refresh', ...accountArgs);
          await verifyHostedBridgeAccounts(
            bridge,
            serverId,
            tokenFile,
            process.env.BRIDGE_OIDC_ISSUER,
            process.env.BRIDGE_HOSTED_AUTH_LAYOUT === 'single-host'
          );
          if (process.env.BRIDGE_HOSTED_AUTH_LAYOUT === 'single-host') {
            console.log(
              'Combined host after reboot:',
              JSON.parse(await python('hosted_auth_aws.py', '--inspect-host'))
            );
          }
        } finally {
          await server.stop();
        }
        if (process.env.BRIDGE_HOSTED_AUTH_LAYOUT === 'single-host') {
          const { stdout } = await exec(
            'npm',
            [
              'exec',
              '--',
              'vitest',
              'run',
              '--config',
              'vitest.integration.config.ts',
              'src/integration/__tests__/bridge.hosted-auth.e2e.integration.test.ts',
            ],
            {
              cwd: path.join(root, 'packages/frontend-sdk'),
              timeout: 180_000,
              env: {
                ...process.env,
                BRIDGE_HOSTED_AUTH_E2E: '1',
                BRIDGE_HOSTED_AUTH_TOKEN_FILE: path.join(accounts, 'tokens.json'),
              },
            }
          );
          console.log('Existing hosted-auth consumer:', stdout);
        }
      },
      30 * 60_000
    );
  }
);
