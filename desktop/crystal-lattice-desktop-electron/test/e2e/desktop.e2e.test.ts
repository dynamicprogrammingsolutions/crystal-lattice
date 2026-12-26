import { _electron as electron, type ElectronApplication } from 'playwright-core';
import { mkdtemp, rm } from 'node:fs/promises';
import { createServer, type Server } from 'node:http';
import { networkInterfaces, tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import {
  startBackendServer,
  type StartedServer,
} from '../../../../packages/frontend-sdk/src/integration/harness';

/**
 * Launches the real desktop application and completes the core loop against a
 * real server, through the production path: the shared UI, the preload
 * bridge, and the application process performing the requests.
 *
 * The server uses the same credential-free provider as the web UI's
 * real-backend tests.
 */

const packageRoot = fileURLToPath(new URL('../..', import.meta.url));
const PACKAGED_EXECUTABLE = path.join(
  'release',
  'mac-universal',
  'Crystal Lattice.app',
  'Contents',
  'MacOS',
  'Crystal Lattice',
);

/** An address of this machine on its local network, if it has one. */
const lanAddress = Object.values(networkInterfaces())
  .flat()
  .find((address) => address && address.family === 'IPv4' && !address.internal)?.address;

/** Streams text chunks, so a reply is visible while it is being produced. */
const SERVER_CONFIG = {
  providers: {
    test_provider: {
      provider: 'deterministic_stream',
      model: 'test-model',
      timeout: 60,
      stream_chunk_count: 5,
      stream_chunk_delay_ms: 100,
    },
  },
  plugins: ['plugins.deterministic_stream_provider.DeterministicStreamProvider'],
  agents: { default: { provider: 'test_provider' } },
};

const UI_TIMEOUT_MS = 30000;
/** An application that does not come up at all fails in this time. */
const LAUNCH_TIMEOUT_MS = 60000;

/**
 * A server on the local network. It answers the request a connection is
 * validated with, and records what it is asked, so the test can see that a
 * request reached it over the network.
 */
async function startLanServer(address: string) {
  const requests: string[] = [];
  const server: Server = createServer((request, response) => {
    requests.push(`${request.method} ${request.url}`);
    const data = request.url?.startsWith('/agents') ? { agents: ['default'] } : { sessions: [] };
    response.writeHead(200, { 'content-type': 'application/json' });
    response.end(JSON.stringify(data));
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, address, () => resolve());
  });
  const port = (server.address() as { port: number }).port;
  return {
    port,
    requests,
    stop: () => new Promise<void>((resolve) => server.close(() => resolve())),
  };
}

function launch(userDataDirectory: string): Promise<ElectronApplication> {
  // The switch keeps the test's saved connections away from the application
  // data of the person running it.
  const userData = `--user-data-dir=${userDataDirectory}`;
  const options = { args: [userData], timeout: LAUNCH_TIMEOUT_MS };
  if (process.env.CRYSTAL_LATTICE_E2E_PACKAGED) {
    return electron.launch({
      ...options,
      executablePath: path.join(packageRoot, PACKAGED_EXECUTABLE),
    });
  }
  return electron.launch({ ...options, args: [packageRoot, userData], cwd: packageRoot });
}

describe('the desktop application', () => {
  let server: StartedServer;
  let userDataDirectory: string;

  beforeAll(async () => {
    server = await startBackendServer({ config: SERVER_CONFIG });
    userDataDirectory = await mkdtemp(path.join(tmpdir(), 'crystal-lattice-desktop-e2e-'));
  });

  afterAll(async () => {
    if (server) {
      await server.stop();
    }
    if (userDataDirectory) {
      await rm(userDataDirectory, { recursive: true, force: true });
    }
  });

  it('completes the core loop, keeps the saved connection, and keeps its renderer away from the network', async () => {
    const application = await launch(userDataDirectory);
    const pageErrors: string[] = [];
    const created: { sessionId: string | null } = { sessionId: null };

    try {
      const page = await application.firstWindow();
      page.on('pageerror', (error) => pageErrors.push(error.message));
      // The shared UI is up, so the page has loaded.
      await page.getByTestId('connection-status').waitFor({ timeout: UI_TIMEOUT_MS });

      // The window keeps Electron's security defaults.
      const windowSettings = await application.evaluate(({ BrowserWindow }) => {
        const window = BrowserWindow.getAllWindows()[0];
        // Reads back the preferences the window was created with. Electron
        // keeps this reader out of its typings, so the test fails loudly if
        // the reader is ever gone, instead of passing on a guess.
        const contents = window.webContents as unknown as {
          getLastWebPreferences?: () => Record<string, unknown>;
        };
        if (typeof contents.getLastWebPreferences !== 'function') {
          throw new Error('Electron no longer reports the web preferences of a window.');
        }
        const preferences = contents.getLastWebPreferences();
        return {
          contextIsolation: preferences.contextIsolation,
          nodeIntegration: preferences.nodeIntegration,
          sandbox: preferences.sandbox,
          webviewTag: preferences.webviewTag,
          url: window.webContents.getURL(),
        };
      });
      expect(windowSettings).toEqual({
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        webviewTag: false,
        url: 'app://crystal-lattice/index.html',
      });

      // The engine states on the page's console why it refused a request, so
      // the reason can be read instead of guessed from a rejected `fetch`.
      const consoleMessages: string[] = [];
      page.on('console', (message) => consoleMessages.push(message.text()));

      // The renderer: no Node, the bridge's six operations, and no network.
      // The three of the bridge's account ask the application process; the
      // sign-in, the credentials, and the bridge's requests stay there.
      const renderer = await page.evaluate(async (url) => {
        const scope = window as unknown as Record<string, unknown>;
        let network: string;
        try {
          await fetch(url);
          network = 'reached';
        } catch {
          network = 'blocked';
        }
        return {
          node: scope.require !== undefined || scope.process !== undefined,
          bridge: Object.keys((scope.crystalLattice ?? {}) as object).sort(),
          network,
        };
      }, `${server.baseUrl}/renderer-network-probe`);
      expect(renderer).toEqual({
        node: false,
        bridge: [
          'bridgeCall',
          'bridgeConfiguration',
          'onBridgeChanged',
          'onReply',
          'openExternalUrl',
          'send',
        ],
        network: 'blocked',
      });

      // The application process reaches the same server.
      expect(
        await application.evaluate(
          async (_electron, url) => (await fetch(url)).status,
          `${server.baseUrl}/agents`,
        ),
      ).toBe(200);

      // A rejected `fetch` does not prove the request stayed inside: without
      // the policy, the engine would still refuse the response, because the
      // server sends no CORS header, after the request itself went out. The
      // engine's own statement settles it: the policy stopped the request.
      await expect
        .poll(() => consoleMessages.find((text) => text.includes('renderer-network-probe')) ?? '', {
          timeout: UI_TIMEOUT_MS,
        })
        // The engine's wording for a request its policy stopped; it names the directive.
        .toContain(
          'violates the following Content Security Policy directive: "connect-src \'none\'"',
        );
      expect(consoleMessages.join('\n')).not.toContain('CORS policy');

      // Connect to the server.
      const status = page.getByTestId('connection-status');
      await expect
        .poll(() => status.textContent(), { timeout: UI_TIMEOUT_MS })
        .toBe('Not connected');
      await page.getByTestId('connection-host').fill('127.0.0.1');
      await page.getByTestId('connection-port').fill(String(server.port));
      await page.getByTestId('connection-connect').click();
      await expect.poll(() => status.textContent(), { timeout: UI_TIMEOUT_MS }).toBe('Connected');

      // Create a session; the list shows it selected.
      await page.getByTestId('sessions-new').click();
      await page.getByTestId('conversation-view').waitFor({ timeout: UI_TIMEOUT_MS });
      const selectedRow = page.locator('[aria-current="true"][data-testid^="session-row-"]');
      await selectedRow.waitFor({ timeout: UI_TIMEOUT_MS });
      created.sessionId = ((await selectedRow.getAttribute('data-testid')) ?? '').slice(
        'session-row-'.length,
      );
      expect(created.sessionId).not.toBe('');

      // Send, and read the streamed reply.
      await page.getByTestId('composer-input').fill('stream this please');
      await page.getByTestId('composer-send').click();
      await expect
        .poll(() => page.getByTestId('message-0').textContent(), { timeout: UI_TIMEOUT_MS })
        .toBe('stream this please');
      await expect
        .poll(
          () => page.locator('[data-testid="message-1"][data-role="assistant"]').textContent(),
          { timeout: UI_TIMEOUT_MS },
        )
        .toMatch(/\S/);

      // A web link opens in the system browser, through the application
      // process. The one call that would open the browser is replaced in that
      // process for the rest of the run, so that the test proves the whole
      // path and touches nothing outside the application.
      await application.evaluate((electron) => {
        const record = globalThis as unknown as { openedByTheApplication: string[] };
        record.openedByTheApplication = [];
        electron.shell.openExternal = (async (url: string) => {
          record.openedByTheApplication.push(url);
        }) as typeof electron.shell.openExternal;
      });
      await page
        .getByTestId('composer-input')
        .fill('Read [the docs](https://example.com/docs), please');
      await page.getByTestId('composer-send').click();
      const link = page.locator('[data-testid="message-2"]').getByTestId('link');
      await link.waitFor({ timeout: UI_TIMEOUT_MS });
      await link.click();
      await expect
        .poll(
          () =>
            application.evaluate(
              () =>
                (globalThis as unknown as { openedByTheApplication: string[] })
                  .openedByTheApplication,
            ),
          { timeout: UI_TIMEOUT_MS },
        )
        .toEqual(['https://example.com/docs']);
      // The page itself went nowhere.
      expect(page.url()).toBe('app://crystal-lattice/index.html');
    } finally {
      await application.close();
    }

    const sessionId = created.sessionId ?? '';
    expect(sessionId).not.toBe('');

    // Launch again: the saved connection and the session are still there.
    const relaunched = await launch(userDataDirectory);
    try {
      const page = await relaunched.firstWindow();
      page.on('pageerror', (error) => pageErrors.push(error.message));

      const savedConnection = page.locator('[data-testid^="connection-saved-"]').first();
      await savedConnection.waitFor({ timeout: UI_TIMEOUT_MS });
      await savedConnection.click();
      await expect
        .poll(() => page.getByTestId('connection-status').textContent(), { timeout: UI_TIMEOUT_MS })
        .toBe('Connected');
      await page.getByTestId(`session-row-${sessionId}`).waitFor({ timeout: UI_TIMEOUT_MS });
    } finally {
      await relaunched.close();
    }

    expect(pageErrors).toEqual([]);
  });

  // Browsers treat the loopback address as trustworthy, so the first test
  // says nothing about a server on the local network. This one uses an
  // address of the machine itself, and is skipped where there is none.
  it.runIf(Boolean(lanAddress))(
    'connects to a server on the local network over plain HTTP',
    async () => {
      if (!lanAddress) {
        return;
      }
      const lanServer = await startLanServer(lanAddress);
      const application = await launch(userDataDirectory);
      try {
        const page = await application.firstWindow();
        await page.getByTestId('connection-status').waitFor({ timeout: UI_TIMEOUT_MS });

        await page.getByTestId('connection-host').fill(lanAddress);
        await page.getByTestId('connection-port').fill(String(lanServer.port));
        await page.getByTestId('connection-connect').click();

        await expect
          .poll(() => page.getByTestId('connection-status').textContent(), {
            timeout: UI_TIMEOUT_MS,
          })
          .toBe('Connected');
        expect(lanServer.requests).toContain('GET /agents');
        await page.getByTestId('sessions-empty').waitFor({ timeout: UI_TIMEOUT_MS });
      } finally {
        await application.close();
        await lanServer.stop();
      }
    },
  );
});
