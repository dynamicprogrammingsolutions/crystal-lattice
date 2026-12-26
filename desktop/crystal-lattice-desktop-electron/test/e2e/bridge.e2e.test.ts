import { _electron as electron, type ElectronApplication } from 'playwright-core';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

/**
 * The desktop application signs in to the account of a bridge, through the
 * production path: the preload bridge, the application process that owns the
 * sign-in, its protected store, and the loopback port that receives the
 * return.
 *
 * It runs on the local sign-in environment only, which brings the provider,
 * the bridge, and a server of the test account up:
 *
 *     npm run integration:bridge:web-sign-in -- --shell electron
 *
 * The gate is the environment's: the bridge's address, and the command that
 * opens the sign-in page in a scripted browser in place of the person's own.
 * Without them the test is skipped, and says so.
 */

const packageRoot = fileURLToPath(new URL('../..', import.meta.url));
const BRIDGE_URL = process.env.CRYSTAL_LATTICE_SIGN_IN_BRIDGE_URL;
const OPENER = process.env.CRYSTAL_LATTICE_SIGN_IN_OPENER;
const gated = Boolean(BRIDGE_URL && OPENER);

const LAUNCH_TIMEOUT_MS = 60_000;
/** A sign-in by way of the provider, in a browser of its own. */
const SIGN_IN_TIMEOUT_MS = 120_000;
const CONNECT_TIMEOUT_MS = 30_000;

const STATUS = '[data-testid="bridge-account-status"]';

describe.skipIf(!gated)('the desktop application on the local sign-in environment', () => {
  let application: ElectronApplication | null = null;
  let userDataDirectory = '';

  beforeAll(async () => {
    userDataDirectory = await mkdtemp(path.join(tmpdir(), 'crystal-lattice-e2e-'));
    application = await electron.launch({
      // The switch keeps the test's account and connections away from the
      // application data of the person running it.
      args: [packageRoot, `--user-data-dir=${userDataDirectory}`],
      cwd: packageRoot,
      env: {
        ...process.env,
        CRYSTAL_LATTICE_BRIDGE_URL: BRIDGE_URL as string,
        CRYSTAL_LATTICE_SIGN_IN_OPENER: OPENER as string,
      },
      timeout: LAUNCH_TIMEOUT_MS,
    });
  });

  afterAll(async () => {
    await application?.close();
    if (userDataDirectory) {
      await rm(userDataDirectory, { recursive: true, force: true });
    }
  });

  it('signs in through the system browser and the loopback port, lists the servers, and connects through the bridge', async () => {
    if (!application) {
      throw new Error('The application did not launch.');
    }
    const page = await application.firstWindow();
    const errors: string[] = [];
    page.on('console', (message) => {
      if (message.type() === 'error') {
        errors.push(message.text());
      }
    });
    // The shared UI is up, so the page has loaded.
    await page.getByTestId('connection-view').waitFor({ timeout: CONNECT_TIMEOUT_MS });

    // The account is read from the application process at start.
    await page.locator(`${STATUS}[data-state="signed_out"]`).waitFor({
      timeout: CONNECT_TIMEOUT_MS,
    });
    console.log('1. The application opened, and the account is signed out.');

    await page.locator('[data-testid="bridge-sign-in"]').click();
    // The sign-in page opens in the browser the environment named; the
    // application receives the return on its loopback port, and is told.
    await page.locator(`${STATUS}[data-state="signed_in"]`).waitFor({
      timeout: SIGN_IN_TIMEOUT_MS,
    });
    const name = await page.locator('[data-testid="bridge-account-name"]').innerText();
    console.log(`2. The sign-in was seen through to the account “${name.trim()}”.`);

    const servers = page.locator('[data-testid^="bridge-server-"]');
    await servers.first().waitFor({ timeout: CONNECT_TIMEOUT_MS });
    console.log(`3. The account's servers are listed: ${await servers.count()}.`);

    await servers.first().click();
    await page
      .getByTestId('connection-status')
      .getByText('Connected', { exact: true })
      .waitFor({ timeout: CONNECT_TIMEOUT_MS });
    await page.locator('[data-testid="sessions-view"]').waitFor({ timeout: CONNECT_TIMEOUT_MS });
    console.log('4. Connected through the bridge; the server answered with its sessions.');

    // The page holds no token: the sign-in, the credentials, and the bridge's
    // requests live in the application process.
    const stored = await page.evaluate(() =>
      [localStorage, sessionStorage].map((storage) =>
        Object.keys(storage).flatMap((key) => [key, storage.getItem(key) ?? '']),
      ),
    );
    const text = JSON.stringify(stored);
    expect(text).not.toMatch(/access_token|refresh_token|Bearer /);

    // The renderer still reaches nothing by itself.
    expect(
      errors.filter((message) => /Content Security Policy|Refused to connect/i.test(message)),
    ).toEqual([]);

    await page.locator('[data-testid="bridge-sign-out"]').click();
    await page
      .locator(`${STATUS}[data-state="signed_out"]`)
      .waitFor({ timeout: CONNECT_TIMEOUT_MS });
    await page
      .getByTestId('connection-status')
      .getByText('Not connected', { exact: true })
      .waitFor({ timeout: CONNECT_TIMEOUT_MS });
    console.log('5. Signed out: the servers went, and the connection ended.');
  });
});
