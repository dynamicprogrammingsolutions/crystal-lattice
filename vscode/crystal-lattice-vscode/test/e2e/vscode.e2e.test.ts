import {
  _electron as electron,
  type ElectronApplication,
  type Frame,
  type Page,
} from 'playwright-core';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { createServer, type Server } from 'node:http';
import { networkInterfaces, tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { downloadAndUnzipVSCode } from '@vscode/test-electron';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import {
  startBackendServer,
  type StartedServer,
} from '../../../../packages/frontend-sdk/src/integration/harness';

/**
 * The extension in the real VS Code.
 *
 * Each test launches the VS Code build that the test tool downloads, with a
 * temporary profile and an empty workspace, and drives the workbench and the
 * webview of the extension. The server is a real one, started by the shared
 * harness, with the credential-free provider the web UI's real-backend tests
 * use. Nothing here touches the VS Code installation or the profile of the
 * person running the tests.
 *
 * With `CRYSTAL_LATTICE_E2E_PACKAGED=1`, the extension is not loaded from
 * source: the packaged VSIX is installed into the temporary profile first.
 */

const packageRoot = fileURLToPath(new URL('../..', import.meta.url));
const PACKAGED = process.env.CRYSTAL_LATTICE_E2E_PACKAGED === '1';
const VSIX = path.join(packageRoot, 'release', 'crystal-lattice-0.0.0.vsix');

/** The VS Code the development machine has installed, so the first look happens on the same version. */
const VSCODE_VERSION = '1.142.0';

// VS Code starts in about 16 seconds on an idle machine. These limits leave
// room for one that is busy with other work.
const LAUNCH_TIMEOUT_MS = 240000;
const UI_TIMEOUT_MS = 60000;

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

/** An address of this machine on its local network, if it has one. */
const lanAddress = Object.values(networkInterfaces())
  .flat()
  .find((address) => address && address.family === 'IPv4' && !address.internal)?.address;

const temporaryDirectories: string[] = [];
let server: StartedServer;
let vscodeExecutable: string;

beforeAll(async () => {
  server = await startBackendServer({ config: SERVER_CONFIG });
  vscodeExecutable = await downloadAndUnzipVSCode(VSCODE_VERSION);
}, LAUNCH_TIMEOUT_MS * 2);

afterAll(async () => {
  await server?.stop();
  for (const directory of temporaryDirectories.splice(0)) {
    rmSync(directory, { recursive: true, force: true });
  }
});

function temporaryDirectory(label: string): string {
  const directory = mkdtempSync(path.join(tmpdir(), `crystal-lattice-vscode-${label}-`));
  temporaryDirectories.push(directory);
  return directory;
}

interface Profile {
  /** A profile that can be reused: what VS Code keeps survives a relaunch. */
  directory: string;
}

function createProfile(label: string): Profile {
  const directory = temporaryDirectory(label);
  mkdirSync(path.join(directory, 'data'), { recursive: true });
  mkdirSync(path.join(directory, 'extensions'), { recursive: true });
  return { directory };
}

/** Installs the packaged extension into a profile, with the command-line tool of the downloaded build. */
/** Where VS Code puts the extension once it is installed. */
function installedExtensionDirectory(profile: Profile): string {
  return path.join(profile.directory, 'extensions', 'crystal-lattice.crystal-lattice-0.0.0');
}

function installPackagedExtension(profile: Profile): void {
  if (existsSync(installedExtensionDirectory(profile))) {
    return;
  }
  if (!existsSync(VSIX)) {
    throw new Error(`There is no packaged extension at ${VSIX}. Run: npm run vscode:package`);
  }
  // The executable is <application>/Contents/MacOS/Code; the tool is in <application>/Contents.
  const contents = path.dirname(path.dirname(vscodeExecutable));
  const cli = path.join(contents, 'Resources', 'app', 'bin', 'code');
  execFileSync(
    cli,
    [
      '--user-data-dir',
      path.join(profile.directory, 'data'),
      '--extensions-dir',
      path.join(profile.directory, 'extensions'),
      '--install-extension',
      VSIX,
    ],
    { stdio: 'pipe' },
  );
}

interface RunningVSCode {
  application: ElectronApplication;
  page: Page;
  /** Statements the engine printed for this page, including those of the webview. */
  console: string[];
  close(): Promise<void>;
}

async function launchVSCode(profile: Profile): Promise<RunningVSCode> {
  if (PACKAGED) {
    installPackagedExtension(profile);
  }
  const workspace = temporaryDirectory('workspace');
  const console_: string[] = [];
  const application = await electron.launch({
    executablePath: vscodeExecutable,
    args: [
      ...(PACKAGED ? [] : [`--extensionDevelopmentPath=${packageRoot}`]),
      `--user-data-dir=${path.join(profile.directory, 'data')}`,
      `--extensions-dir=${path.join(profile.directory, 'extensions')}`,
      '--skip-release-notes',
      '--skip-welcome',
      '--disable-telemetry',
      '--disable-updates',
      '--disable-workspace-trust',
      '--new-window',
      workspace,
    ],
    timeout: LAUNCH_TIMEOUT_MS,
  });
  const page = await application.firstWindow();
  page.on('console', (message) => {
    if (message.type() === 'error') {
      console_.push(message.text());
    }
  });
  await page.waitForSelector('.monaco-workbench', { timeout: LAUNCH_TIMEOUT_MS });
  return {
    application,
    page,
    console: console_,
    close: () => application.close(),
  };
}

/**
 * Runs a command from the Command Palette, and returns once Enter is pressed.
 *
 * Enter is pressed only once the palette's focused row is the wanted
 * command. Keys typed while the palette is still opening can be dropped, and
 * an incomplete query would run whichever command happens to be focused. So
 * when the focused row is not the command after a short wait, the palette is
 * opened again rather than waited for.
 *
 * Returns false when the palette did not offer the command.
 */
async function runCommand(running: RunningVSCode, title: string): Promise<boolean> {
  const PALETTE_ATTEMPTS = 4;
  for (let attempt = 1; attempt <= PALETTE_ATTEMPTS; attempt++) {
    await running.page.keyboard.press('Escape');
    await running.page.keyboard.press('F1');
    const palette = running.page.locator('.quick-input-widget');
    try {
      await palette.waitFor({ state: 'visible', timeout: 10000 });
      await running.page.waitForTimeout(300);
      await running.page.keyboard.type(title);
      await running.page.waitForFunction(
        (wanted) =>
          document
            .querySelector('.quick-input-list .monaco-list-row.focused')
            ?.textContent?.trim()
            .startsWith(wanted) === true,
        title,
        { timeout: 8000 },
      );
    } catch {
      continue;
    }
    await running.page.keyboard.press('Enter');
    return true;
  }
  await running.page.keyboard.press('Escape');
  return false;
}

/**
 * The frames of the page that hold the shared UI.
 *
 * A webview's content frame is replaced while it loads, so a frame can vanish
 * between listing it and looking inside it. Such a frame is skipped: it is
 * not the one looked for.
 */
async function pageHasTheView(running: RunningVSCode): Promise<Frame[]> {
  const found: Frame[] = [];
  for (const frame of running.page.frames()) {
    try {
      if ((await frame.locator('[data-testid="layout-narrow"]').count()) > 0) {
        found.push(frame);
      }
    } catch {
      // The frame is gone; the next listing no longer has it.
    }
  }
  return found;
}

/** Waits until the webview of the extension shows the shared UI. */
async function waitForTheView(running: RunningVSCode): Promise<boolean> {
  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    if ((await pageHasTheView(running)).length > 0) {
      return true;
    }
    await running.page.waitForTimeout(250);
  }
  return false;
}

/**
 * Shows the view, as a person can: with the command "Crystal Lattice: Open",
 * or, when the Command Palette does not offer it, by pressing its entry in
 * the Activity Bar.
 */
async function openCrystalLattice(running: RunningVSCode): Promise<void> {
  if ((await runCommand(running, 'Crystal Lattice: Open')) && (await waitForTheView(running))) {
    return;
  }
  const entry = running.page.locator('.activitybar .action-item', { hasText: 'Crystal Lattice' });
  await entry.first().click({ timeout: UI_TIMEOUT_MS });
  if (await waitForTheView(running)) {
    return;
  }
  throw new Error(
    'The view did not open. Frames: ' +
      running.page
        .frames()
        .map((frame) => frame.url().slice(0, 60))
        .join(' | '),
  );
}

/** The frame of the extension's webview: the one that holds the shared UI. */
async function findWebview(running: RunningVSCode): Promise<Frame> {
  const deadline = Date.now() + UI_TIMEOUT_MS;
  while (Date.now() < deadline) {
    const found = await pageHasTheView(running);
    if (found.length > 0) {
      return found[0];
    }
    await running.page.waitForTimeout(250);
  }
  throw new Error(
    'The webview of the extension did not appear. Frames: ' +
      running.page
        .frames()
        .map((frame) => frame.url().slice(0, 60))
        .join(' | '),
  );
}

/** Errors of the page itself, from the moment this is called. Returns a function that reads them. */
async function collectPageErrors(view: Frame): Promise<() => Promise<string[]>> {
  await view.evaluate(() => {
    const record = globalThis as { __crystalLatticePageErrors?: string[] };
    record.__crystalLatticePageErrors = [];
    const describe = (value: unknown): string =>
      value instanceof Error ? `${value.name}: ${value.message}` : String(value);
    window.addEventListener('error', (event) =>
      record.__crystalLatticePageErrors?.push(describe(event.error ?? event.message)),
    );
    window.addEventListener('unhandledrejection', (event) =>
      record.__crystalLatticePageErrors?.push(`unhandled rejection: ${describe(event.reason)}`),
    );
  });
  return () =>
    view.evaluate(
      () =>
        (globalThis as { __crystalLatticePageErrors?: string[] }).__crystalLatticePageErrors ?? [],
    );
}

/** The server's address, split the way the connect form asks for it. */
function serverAddress(): { host: string; port: string } {
  const url = new URL(server.baseUrl);
  return { host: url.hostname, port: url.port };
}

/** Connects to a server through the connection view, and comes back to the conversation. */
async function connectTo(running: RunningVSCode, host: string, port: string): Promise<void> {
  const view = await findWebview(running);
  await view.getByTestId('narrow-connection').click();
  await view.getByTestId('connection-host').fill(host);
  await view.getByTestId('connection-port').fill(port);
  await view.getByTestId('connection-connect').click();
  await view
    .locator('[data-testid="connection-indicator"][data-state="connected"]')
    .waitFor({ timeout: UI_TIMEOUT_MS });
  await view.getByTestId('narrow-connection-close').click();
  await view.getByTestId('narrow-connection-dialog').waitFor({ state: 'detached' });
}

/** Lets the page try to reach a server by itself, and reports how the policy answered. */
async function attemptFromThePage(view: Frame, url: string): Promise<Record<string, string>> {
  return view.evaluate(async (target) => {
    const report = new Promise<Record<string, string>>((resolve) => {
      document.addEventListener(
        'securitypolicyviolation',
        (event) => {
          const violation = event as SecurityPolicyViolationEvent;
          resolve({
            effectiveDirective: violation.effectiveDirective,
            violatedDirective: violation.violatedDirective,
            disposition: violation.disposition,
            blockedURI: violation.blockedURI,
          });
        },
        { once: true },
      );
    });
    let outcome = 'reached';
    try {
      await fetch(target);
    } catch {
      outcome = 'blocked';
    }
    return {
      outcome,
      ...(await Promise.race([
        report,
        new Promise<Record<string, string>>((resolve) =>
          setTimeout(() => resolve({ effectiveDirective: 'none reported' }), 5000),
        ),
      ])),
    };
  }, url);
}

describe('the extension in real VS Code', () => {
  it('completes the core loop in the webview, keeps the saved connection, and keeps the page away from the network', async () => {
    const profile = createProfile('core');
    const running = await launchVSCode(profile);
    try {
      await openCrystalLattice(running);
      const view = await findWebview(running);
      const pageErrors = await collectPageErrors(view);

      // The page is the one the extension composes: its script and styles are the extension's own.
      const pageFacts = await view.evaluate(() => {
        const policy = document.querySelector<HTMLMetaElement>(
          'meta[http-equiv="Content-Security-Policy"]',
        )?.content;
        const references = [
          ...Array.from(document.querySelectorAll('script[src]')).map(
            (element) => (element as HTMLScriptElement).src,
          ),
          ...Array.from(document.querySelectorAll('link[href]')).map(
            (element) => (element as HTMLLinkElement).href,
          ),
        ];
        return {
          policy: policy ?? null,
          references,
          scriptHasNonce: Array.from(document.querySelectorAll('script[src]')).every((element) =>
            element.hasAttribute('nonce'),
          ),
          hasNode: typeof (globalThis as { process?: unknown }).process !== 'undefined',
          hasBridge:
            typeof (globalThis as { acquireVsCodeApi?: unknown }).acquireVsCodeApi === 'function',
          themeClass: document.documentElement.classList.contains('crystal-lattice-vscode-theme'),
          background: getComputedStyle(document.documentElement)
            .getPropertyValue('--cl-background')
            .trim(),
          editorBackground: getComputedStyle(document.documentElement)
            .getPropertyValue('--vscode-editor-background')
            .trim(),
        };
      });

      expect(pageFacts.policy).toContain("default-src 'none'");
      expect(pageFacts.policy).toContain("script-src 'nonce-");
      expect(pageFacts.policy).not.toContain('connect-src');
      expect(pageFacts.scriptHasNonce).toBe(true);
      expect(pageFacts.references.length).toBeGreaterThan(1);
      for (const reference of pageFacts.references) {
        expect(reference).toMatch(/^https:\/\/[^/]*vscode-(resource|webview)\./);
        expect(reference).not.toContain(server.baseUrl.replace(/^http:\/\//, ''));
      }
      expect(pageFacts.hasNode).toBe(false);
      expect(pageFacts.hasBridge).toBe(true);

      // The page's own colors follow the VS Code theme.
      expect(pageFacts.themeClass).toBe(true);
      expect(pageFacts.background).toBe(pageFacts.editorBackground);

      // The page reaches no server by itself. Its policy stops the attempt, and
      // the page reports the violation. A cross-origin stop fires no such
      // event, so this tells the two apart.
      const probe = `${server.baseUrl}/renderer-network-probe`;
      const ownAttempt = await attemptFromThePage(view, probe);
      expect(ownAttempt).toEqual({
        outcome: 'blocked',
        effectiveDirective: 'connect-src',
        violatedDirective: 'connect-src',
        disposition: 'enforce',
        blockedURI: probe,
      });

      // The core loop.
      const { host, port } = serverAddress();
      await connectTo(running, host, port);
      await view.getByTestId('new-session-action').click();
      await view.getByTestId('conversation-view').waitFor({ timeout: UI_TIMEOUT_MS });
      await view.getByTestId('composer-input').fill('Hello from VS Code');
      await view.getByTestId('composer-send').click();
      await view.locator('[data-testid="message-0"]').getByText('Hello from VS Code').waitFor();
      await view
        .locator('[data-testid="message-1"][data-role="assistant"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.waitForFunction(
        () =>
          (document.querySelector('[data-testid="message-1"]')?.textContent?.trim().length ?? 0) >
          20,
        undefined,
        { timeout: UI_TIMEOUT_MS },
      );

      // The session list opens from the action bar, and choosing a session closes it.
      await view.getByTestId('narrow-sessions').click();
      await view
        .locator('[data-testid^="session-row-"]')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.locator('[data-testid^="session-row-"]').first().click();
      await view.getByTestId('narrow-sessions-dialog').waitFor({ state: 'detached' });
      expect(await view.getByTestId('conversation-view').count()).toBe(1);

      // Errors of the page itself are collected by the page.
      expect(await pageErrors()).toEqual([]);
    } finally {
      await running.close();
    }

    // The saved connection is still there after VS Code is quit and opened again.
    const relaunched = await launchVSCode(profile);
    try {
      await openCrystalLattice(relaunched);
      const view = await findWebview(relaunched);
      await view.getByTestId('narrow-connection').click();
      await view
        .locator('[data-testid^="connection-saved-"]')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.locator('[data-testid^="connection-saved-"]').first().click();
      await view
        .locator('[data-testid="connection-indicator"][data-state="connected"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.getByTestId('narrow-connection-close').click();
      await view.getByTestId('narrow-connection-dialog').waitFor({ state: 'detached' });
      await view.getByTestId('narrow-sessions').click();
      await view
        .locator('[data-testid^="session-row-"]')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
    } finally {
      await relaunched.close();
    }
  });

  it.runIf(Boolean(lanAddress))(
    'connects to a server on the local network over plain HTTP',
    async () => {
      let asked = 0;
      const lanServer: Server = createServer((_request, response) => {
        asked += 1;
        response.writeHead(200, { 'content-type': 'application/json' });
        response.end(JSON.stringify({ agents: ['default'] }));
      });
      await new Promise<void>((resolve) => lanServer.listen(0, lanAddress!, resolve));
      const port = String((lanServer.address() as { port: number }).port);

      const running = await launchVSCode(createProfile('lan'));
      try {
        await openCrystalLattice(running);
        await connectTo(running, lanAddress!, port);
        const view = await findWebview(running);
        expect(asked).toBeGreaterThan(0);
        await view.getByTestId('narrow-sessions').click();
        await view.getByTestId('sessions-empty').waitFor({ timeout: UI_TIMEOUT_MS });
      } finally {
        await running.close();
        lanServer.close();
      }
    },
  );
});
