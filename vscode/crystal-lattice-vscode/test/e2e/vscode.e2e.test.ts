import {
  _electron as electron,
  type ElectronApplication,
  type Frame,
  type Page,
} from 'playwright-core';
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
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
const MARKDOWN_WITH_REFERENCES = [
  // The server puts its reply after `USER=` on the same line, so the Markdown starts on the next.
  'A message in Markdown.',
  '',
  '## Heading in a message',
  '',
  '- one',
  '- two',
  '',
  '| a | b |',
  '| --- | --- |',
  '| 1 | 2 |',
  '',
  '```ts',
  'const answer = 42;',
  '```',
  '',
  '$$a + b$$',
  '',
  'See `NOTES.md:3`, and [outside](/etc/hosts).',
  '',
  '| Commit | What it holds | Paths |',
  '| --- | --- | --- |',
  '| `Add typography roles and Markdown` | The shared UI package: text roles and their generator, pages, popovers, the Markdown layer | 42 |',
].join('\n');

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

// A profile lives under the system's temporary folder, with this prefix and
// the label. VS Code keeps a socket in it, and a path past 104 characters
// cannot: the labels stay short.
function temporaryDirectory(label: string): string {
  const directory = mkdtempSync(path.join(tmpdir(), `crystal-lattice-vscode-${label}-`));
  temporaryDirectories.push(directory);
  return directory;
}

interface Profile {
  /** A profile that can be reused: what VS Code keeps survives a relaunch. */
  directory: string;
}

/** The settings file of a profile. */
function settingsPath(profile: Profile): string {
  return path.join(profile.directory, 'data', 'User', 'settings.json');
}

/** Replaces the settings of a profile. VS Code follows a change while it runs. */
function writeSettings(profile: Profile, settings: Record<string, unknown>): void {
  writeFileSync(settingsPath(profile), JSON.stringify(settings, null, 2));
}

function createProfile(label: string, settings: Record<string, unknown> = {}): Profile {
  const directory = temporaryDirectory(label);
  mkdirSync(path.join(directory, 'data', 'User'), { recursive: true });
  mkdirSync(path.join(directory, 'extensions'), { recursive: true });
  const profile = { directory };
  writeSettings(profile, { 'workbench.startupEditor': 'none', ...settings });
  return profile;
}

/** Installs the packaged extension into a profile, with the command-line tool of the downloaded build. */
/** Where VS Code puts the extension once it is installed. */
function installedExtensionDirectory(profile: Profile): string {
  return path.join(
    profile.directory,
    'extensions',
    'dynamicprogrammingsolutions.crystal-lattice-0.0.0',
  );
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
  /** The absolute path of the folder the window has open. */
  workspace: string;
  close(): Promise<void>;
}

/**
 * The page's development server for a run: started here, as the package's
 * `dev:webview` script does, on a port of its own, unless one is already
 * running for this project. Vite names it when it refuses to start a second
 * one: a person may be working with it, so it is used as it is, and left
 * running.
 */
async function startPageServer(): Promise<{ address: string; stop(): Promise<void> }> {
  const port = await freePort();
  const child = spawn('npm', ['run', 'dev:webview'], {
    cwd: packageRoot,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, CRYSTAL_LATTICE_PAGE_SERVER_PORT: String(port) },
  });
  const stopped = new Promise<void>((resolve) => child.on('exit', () => resolve()));
  let output = '';
  child.stdout.on('data', (chunk: Buffer) => {
    output += chunk.toString();
  });
  child.stderr.on('data', (chunk: Buffer) => {
    output += chunk.toString();
  });
  const another = () =>
    /another Vite dev process for this project at (http:\/\/[^\s/]+)\/?/.exec(output)?.[1];
  let state: string;
  try {
    await expect
      .poll(
        () =>
          /ready in|Local:/.test(output)
            ? 'serving'
            : another()
              ? 'another'
              : /is in use|EADDRINUSE/.test(output)
                ? 'refused'
                : 'starting',
        { timeout: 120_000, interval: 250 },
      )
      .not.toBe('starting');
    state = /ready in|Local:/.test(output) ? 'serving' : another() ? 'another' : 'refused';
  } catch (error) {
    child.kill('SIGTERM');
    await stopped;
    throw new Error(`The page's development server did not start:\n${output}`, { cause: error });
  }
  if (state === 'another') {
    child.kill('SIGTERM');
    await stopped;
    return { address: another()!, stop: async () => undefined };
  }
  if (state !== 'serving') {
    child.kill('SIGTERM');
    await stopped;
    throw new Error(`The page's development server did not start:\n${output}`);
  }
  return {
    address: `http://127.0.0.1:${port}`,
    stop: async () => {
      child.kill('SIGTERM');
      await stopped;
    },
  };
}

/** A port nothing listens on. */
function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const probe = createServer();
    probe.on('error', reject);
    probe.listen(0, '127.0.0.1', () => {
      const address = probe.address();
      const port = address === null || typeof address === 'string' ? 0 : address.port;
      probe.close(() => (port === 0 ? reject(new Error('No free port.')) : resolve(port)));
    });
  });
}

/** The environment of the VS Code to launch: this process's, with what the test adds. */
function environmentOf(additions: Record<string, string>): Record<string, string> {
  const environment: Record<string, string> = {};
  for (const [name, value] of Object.entries({ ...process.env, ...additions })) {
    if (value !== undefined) {
      environment[name] = value;
    }
  }
  return environment;
}

async function launchVSCode(
  profile: Profile,
  environment: Record<string, string> = {},
): Promise<RunningVSCode> {
  if (PACKAGED) {
    installPackagedExtension(profile);
  }
  const workspace = temporaryDirectory('workspace');
  // One file, for a message that refers to it.
  writeFileSync(
    path.join(workspace, 'NOTES.md'),
    '# Notes\n\nFirst line.\nSecond line.\nThird line, where a reference places the cursor.\n',
  );
  // A file in a folder of its own, for a path in prose.
  mkdirSync(path.join(workspace, 'docs'), { recursive: true });
  writeFileSync(path.join(workspace, 'docs', 'guide.md'), '# Guide\n\nSecond line.\nThird line.\n');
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
    env: environmentOf(environment),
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
    workspace,
    close: () => application.close(),
  };
}

/**
 * Runs a command from the Command Palette, and returns once Enter is pressed.
 *
 * The title is inserted as one input event, as a paste would be: keys
 * typed one by one while the palette is still opening can be dropped, and an
 * incomplete query would run whichever command happens to be focused. Enter
 * is pressed only once the palette's focused row is the wanted command, by
 * its full title. When the command is not among the rows after a short wait,
 * the palette is opened again rather than waited for. When it is among them
 * but not in focus, the focus moves to it.
 *
 * Returns false when the palette did not offer the command.
 */
async function runCommand(running: RunningVSCode, title: string): Promise<boolean> {
  const PALETTE_ATTEMPTS = 4;
  const rows = running.page.locator('.quick-input-list .monaco-list-row');
  const focusedRowIs = (wanted: string) =>
    running.page
      .locator('.quick-input-list .monaco-list-row.focused')
      .first()
      .evaluate(
        (row, title) => (row.getAttribute('aria-label') ?? '').replace(/,.*$/, '') === title,
        wanted,
      )
      .catch(() => false);
  for (let attempt = 1; attempt <= PALETTE_ATTEMPTS; attempt++) {
    // The palette is the workbench's. When one of the extension's pages has
    // the focus, a key press goes to that page and does not reach it, so the
    // focus is given to the active editor tab first, when there is one.
    await running.page
      .evaluate(() => {
        const active = document.querySelector<HTMLElement>('.editor-group-container .tab.active');
        active?.focus();
      })
      .catch(() => undefined);
    await running.page.keyboard.press('Escape');
    await running.page.keyboard.press('F1');
    const palette = running.page.locator('.quick-input-widget');
    try {
      await palette.waitFor({ state: 'visible', timeout: 10000 });
      // A moment for the palette to take its focus, so that the text lands in
      // its field. Whether it did is read back; text that was dropped is
      // inserted again, after a longer moment.
      let inserted = false;
      for (let round = 0; round < 3 && !inserted; round += 1) {
        await running.page.waitForTimeout(300 + round * 700);
        // The palette opens with the previous query in its field. Selected text
        // is replaced, so the field is selected first; the `>` that keeps the
        // palette in its command mode is part of that text, and comes back
        // with the title.
        await running.page.keyboard.press('ControlOrMeta+a');
        await running.page.keyboard.insertText(`>${title}`);
        inserted =
          (await running.page
            .locator('.quick-input-widget input')
            .inputValue()
            .catch(() => '')) === `>${title}`;
      }
      if (!inserted) {
        continue;
      }
      await running.page.waitForFunction(
        (wanted) =>
          Array.from(document.querySelectorAll('.quick-input-list .monaco-list-row')).some(
            // The accessible label is the full title; a badge may follow it after a comma.
            (row) => (row.getAttribute('aria-label') ?? '').replace(/,.*$/, '') === wanted,
          ),
        title,
        { timeout: 8000 },
      );
    } catch {
      continue;
    }
    // The palette orders by recency as well as by match, and two of the
    // extension's titles share a prefix, so the wanted command may not be the
    // row in focus: the focus moves to it.
    const position = await rows.evaluateAll(
      (elements, wanted) =>
        elements.findIndex(
          (row) => (row.getAttribute('aria-label') ?? '').replace(/,.*$/, '') === wanted,
        ),
      title,
    );
    if (position < 0) {
      continue;
    }
    for (let move = 0; move < position; move += 1) {
      await running.page.keyboard.press('ArrowDown');
    }
    if (!(await focusedRowIs(title))) {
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

/**
 * Waits until the webview of the extension shows the shared UI. The built
 * page is there well within the default; a page a development server
 * transforms as it is asked for is not, the first time, on a machine that
 * is busy.
 */
async function waitForTheView(running: RunningVSCode, timeoutMs = 20000): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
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
async function openCrystalLattice(running: RunningVSCode, viewTimeoutMs = 20000): Promise<void> {
  if (
    (await runCommand(running, 'Crystal Lattice: Open')) &&
    (await waitForTheView(running, viewTimeoutMs))
  ) {
    return;
  }
  // The entry has no text of its own: the workbench names it by its label.
  const entry = running.page.locator('.activitybar .action-item a[aria-label="Crystal Lattice"]');
  await entry.first().click({ timeout: UI_TIMEOUT_MS });
  // The pointer moves away, so that the entry's tooltip does not stay over the view.
  const away = await running.page.evaluate(() => [innerWidth / 2, innerHeight * 0.6]);
  await running.page.mouse.move(away[0], away[1]);
  if (await waitForTheView(running, viewTimeoutMs)) {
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

/** Waits until an element's computed font size is the one expected. */
async function waitForFontSize(frame: Frame, testId: string, size: string): Promise<void> {
  await frame.waitForFunction(
    ({ testId: wanted, size: expected }) =>
      getComputedStyle(document.querySelector(`[data-testid="${wanted}"]`)!).fontSize === expected,
    { testId, size },
    { timeout: UI_TIMEOUT_MS },
  );
}

function normalizeFamily(family: string): string {
  return family.toLowerCase().replace(/['"]/g, '').replace(/\s+/g, '');
}

/** Shows the page of a frame by its tab, and waits for it. */
async function showPage(frame: Frame, tab: string, page: string): Promise<void> {
  await frame.getByTestId(tab).click();
  await frame.getByTestId(page).waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
}

/**
 * Connects to a server through the connection page of a frame that holds
 * the UI, and comes back to the conversation.
 */
async function connectIn(frame: Frame, host: string, port: string): Promise<void> {
  await showPage(frame, 'narrow-connection', 'narrow-connection-page');
  await frame.getByTestId('narrow-main').waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
  await frame.getByTestId('connection-host').fill(host);
  await frame.getByTestId('connection-port').fill(port);
  await frame.getByTestId('connection-connect').click();
  await frame
    .locator('[data-testid="connection-indicator"][data-state="connected"]')
    .waitFor({ timeout: UI_TIMEOUT_MS });
  await frame.getByTestId('narrow-conversation').click();
  await frame.getByTestId('narrow-main').waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
  await frame
    .getByTestId('narrow-connection-page')
    .waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
}

/** Connects to a server through the view in the side bar. */
async function connectTo(running: RunningVSCode, host: string, port: string): Promise<void> {
  await connectIn(await findWebview(running), host, port);
}

type PageLocation = 'editor' | 'side bar' | 'elsewhere';

/**
 * Where VS Code shows a frame that holds the UI.
 *
 * A webview's frames are not inside the part that shows it: VS Code keeps
 * them in one layer over the workbench, placed above their container. So
 * the location is read from the page's own box, and which part of the
 * workbench it lies over.
 */
async function pageLocation(frame: Frame): Promise<PageLocation> {
  const host = frame.parentFrame();
  const outer = host ? await host.frameElement() : null;
  if (!outer) {
    return 'elsewhere';
  }
  return outer.evaluate((node) => {
    if (!(node instanceof Element)) {
      return 'elsewhere';
    }
    const box = node.getBoundingClientRect();
    const x = box.x + box.width / 2;
    const y = box.y + box.height / 2;
    const liesOver = (selector: string): boolean => {
      const part = document.querySelector(selector);
      if (!part) {
        return false;
      }
      const area = part.getBoundingClientRect();
      return x >= area.x && x <= area.right && y >= area.y && y <= area.bottom;
    };
    if (liesOver('.part.editor')) {
      return 'editor';
    }
    if (liesOver('.part.sidebar')) {
      return 'side bar';
    }
    return 'elsewhere';
  });
}

/** The frame of the UI in a tab of the editor area. */
async function findEditorTab(running: RunningVSCode): Promise<Frame> {
  const deadline = Date.now() + UI_TIMEOUT_MS;
  const seen: string[] = [];
  while (Date.now() < deadline) {
    for (const frame of await pageHasTheView(running)) {
      const location = await pageLocation(frame);
      if (location === 'editor') {
        return frame;
      }
      seen.push(location);
    }
    await running.page.waitForTimeout(250);
  }
  throw new Error(
    'The UI did not appear in a tab of the editor area. Locations: ' + seen.join(', '),
  );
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
    // Font sizes that are not VS Code's defaults, so that following them shows.
    const profile = createProfile('core', { 'window.fontSize': 16, 'editor.fontSize': 18 });
    const running = await launchVSCode(profile);
    try {
      await openCrystalLattice(running);
      const view = await findWebview(running);
      const pageErrors = await collectPageErrors(view);

      // The page asks for the two font sizes, which the extension host reads,
      // since the workbench's does not reach the page as a variable. The text
      // around the content follows the workbench's: the sessions tab is a small
      // button, whose role is the base less two pixels.
      await waitForFontSize(view, 'narrow-sessions', '14px');
      const bases = await view.evaluate(() => {
        const style = getComputedStyle(document.documentElement);
        return {
          ui: style.getPropertyValue('--cl-font-size-ui-base').trim(),
          content: style.getPropertyValue('--cl-font-size-content-base').trim(),
        };
      });
      expect(bases).toEqual({ ui: '16px', content: '18px' });

      // The settings are followed while the view is open.
      writeSettings(profile, {
        'workbench.startupEditor': 'none',
        'window.fontSize': 15,
        'editor.fontSize': 18,
      });
      await waitForFontSize(view, 'narrow-sessions', '13px');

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

      // Message text takes the editor's font size. Its family depends on how it
      // is shown: rendered Markdown takes the workbench's family; code, and a
      // message shown as plain text, take the editor's.
      // Measured on the text itself: the bubble's outer element only inherits.
      const sentText = view.locator('[data-testid="message-0"]').getByText('Hello from VS Code');
      expect(await sentText.evaluate((element) => getComputedStyle(element).fontSize)).toBe('18px');
      // Computed against computed: the engine reports a family in its own
      // spelling, not as the setting spells it.
      const families = await view.evaluate(() => {
        const computed = (variable: string) => {
          const probe = document.createElement('span');
          probe.style.fontFamily = `var(${variable})`;
          document.body.appendChild(probe);
          const family = getComputedStyle(probe).fontFamily;
          probe.remove();
          return family;
        };
        return {
          workbench: computed('--vscode-font-family'),
          editor: computed('--vscode-editor-font-family'),
          code: computed('--cl-font-family-code'),
        };
      });
      const textFamily = await sentText.evaluate((element) => getComputedStyle(element).fontFamily);
      expect(normalizeFamily(textFamily)).toBe(normalizeFamily(families.workbench));
      expect(normalizeFamily(textFamily)).not.toBe(normalizeFamily(families.editor));
      // Code takes the editor's family through the page's own variable.
      expect(normalizeFamily(families.code)).toBe(normalizeFamily(families.editor));

      // The sessions are a page of their own, and choosing a session shows the conversation.
      await showPage(view, 'narrow-sessions', 'narrow-sessions-page');
      await view.getByTestId('narrow-main').waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
      await view
        .locator('[data-testid^="session-row-"]')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.locator('[data-testid^="session-row-"]').first().click();
      await view.getByTestId('narrow-main').waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      await view
        .getByTestId('narrow-sessions-page')
        .waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
      expect(await view.getByTestId('conversation-view').count()).toBe(1);

      // The message range is a popover: it opens next to its control, below
      // it, inside the page, and nothing covers the conversation.
      await view.getByTestId('conversation-message-limit').click();
      const rangePopover = view.getByTestId('message-range-popover');
      await rangePopover.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      // The popover's place is read in the page's own coordinates: a box the
      // automation reports is in those of the whole workbench, where the side
      // bar does not start at zero.
      const readGeometry = () =>
        view.evaluate(() => {
          const box = (testId: string) => {
            const rect = document
              .querySelector(`[data-testid="${testId}"]`)!
              .getBoundingClientRect();
            return { x: rect.x, y: rect.y, width: rect.width, height: rect.height };
          };
          return {
            viewWidth: document.documentElement.clientWidth,
            limit: box('conversation-message-limit'),
            popover: box('message-range-popover'),
          };
        });
      // It is placed after it opens, so it is read again until it is inside the page.
      let geometry = await readGeometry();
      for (let round = 0; round < 15; round += 1) {
        if (
          geometry.popover.x >= 0 &&
          geometry.popover.x + geometry.popover.width <= geometry.viewWidth + 0.5
        ) {
          break;
        }
        await running.page.waitForTimeout(200);
        geometry = await readGeometry();
      }
      const { viewWidth, limit, popover } = geometry;
      expect(popover.y).toBeGreaterThanOrEqual(limit.y + limit.height);
      expect(popover.y - (limit.y + limit.height)).toBeLessThan(16);
      // It reaches under its control, and stays inside the page. Which of its
      // edges lines up with the control's is not asserted: in a panel this
      // narrow, the popover is shifted into view either way.
      expect(popover.x).toBeLessThan(limit.x + limit.width);
      expect(popover.x + popover.width).toBeGreaterThan(limit.x);
      expect(popover.x).toBeGreaterThanOrEqual(0);
      expect(popover.x + popover.width).toBeLessThanOrEqual(viewWidth + 0.5);
      expect(await view.locator('[data-slot="dialog-overlay"]').count()).toBe(0);
      await view.getByTestId('conversation-view').waitFor({ state: 'visible' });
      await view.getByTestId('range-start').press('Escape');
      await rangePopover.waitFor({ state: 'detached', timeout: UI_TIMEOUT_MS });

      // Markdown, and file references, in the real view. The server's reply
      // carries the user's text back.
      // With a link to the test's own server: it can be shown inside VS Code.
      const linkUrl = `http://${host}:${port}/`;
      // … and a file in each form a message gives one: a link, a path in prose,
      // and an absolute path.
      const inProse = `And [the guide](docs/guide.md), docs/guide.md:2 in prose, and ${running.workspace}/NOTES.md:1.`;
      await view
        .getByTestId('composer-input')
        .fill(`${MARKDOWN_WITH_REFERENCES}\n\n[the server](${linkUrl})\n\n${inProse}`);
      await view.getByTestId('composer-send').click();
      await view
        .locator('[data-testid="message-3"][data-role="assistant"] h2')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      const own = view.getByTestId('message-2');
      await own
        .locator('[data-testid="code-block"][data-language="ts"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(await own.locator('.hljs-keyword').first().textContent()).toBe('const');
      expect(await own.locator('.katex-display').count()).toBe(1);
      // One of each construct, and a second table with a long cell.
      expect(await own.getByRole('table').count()).toBe(2);

      // A file name in backticks opens the file in VS Code, at its line.
      await own.locator('[data-testid="file-reference"]', { hasText: 'NOTES.md:3' }).click();
      await running.page
        .locator('.editor-group-container .tab.active', { hasText: 'NOTES.md' })
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(
        await running.page
          .locator('.editor-group-container .active-line-number')
          .first()
          .innerText(),
      ).toBe('3');

      // A file outside the workspace does not open, and VS Code itself says so,
      // in one of its own notifications. The page adds no word.
      await own.locator('[data-testid="file-reference"]', { hasText: 'outside' }).click();
      const notice = running.page
        .locator('.notification-list-item', { hasText: 'outside the workspace' })
        .first();
      await notice.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      expect(await notice.textContent()).toContain('/etc/hosts');
      expect(await own.getByTestId('file-reference-note').count()).toBe(0);

      // Each form of a file reference is the same element, with the codicon of
      // VS Code that goes to a file beside it.
      const references = own.getByTestId('file-reference');
      expect(await references.allTextContents()).toEqual([
        'NOTES.md:3',
        'outside',
        'the guide',
        'docs/guide.md:2',
        `${running.workspace}/NOTES.md:1`,
      ]);
      await own
        .locator('[data-testid="file-reference-actions"] .codicon-go-to-file')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(await own.getByTestId('file-reference-actions').count()).toBe(5);

      // A path in prose opens the file at its line.
      await references.filter({ hasText: 'docs/guide.md:2' }).click();
      await running.page
        .locator('.editor-group-container .tab.active', { hasText: 'guide.md' })
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(
        await running.page
          .locator('.editor-group-container .active-line-number')
          .first()
          .innerText(),
      ).toBe('2');

      // The icon beside a reference shows the path and its place, copies it, and opens it.
      await own.getByTestId('file-reference-actions').first().click();
      const referencePopover = view.getByTestId('file-reference-popover');
      await referencePopover.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      expect(await view.getByTestId('file-reference-address').textContent()).toBe('NOTES.md:3');
      expect(await view.getByTestId('file-reference-detail').textContent()).toBe(
        'Line 3, found by its name in the workspace',
      );
      await view.getByTestId('file-reference-copy').click();
      await view
        .getByTestId('file-reference-copy')
        .filter({ hasText: 'Copied' })
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.getByTestId('file-reference-copy').press('Escape');
      await referencePopover.waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });

      // A right click on a reference opens it or copies its path.
      await references.filter({ hasText: 'docs/guide.md:2' }).click({ button: 'right' });
      const referenceMenu = view.getByTestId('file-reference-menu');
      await referenceMenu.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      expect(await referenceMenu.getByRole('menuitem').allTextContents()).toEqual([
        'Open',
        'Copy path',
      ]);
      await referenceMenu.getByTestId('file-reference-menu-copy').click();
      await referenceMenu.waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });

      // The code of a block is copied through the host: the button says so, and
      // would say otherwise had the host refused.
      await own.getByTestId('code-copy').click();
      await own
        .getByTestId('code-copy')
        .filter({ hasText: 'Copied' })
        .waitFor({ timeout: UI_TIMEOUT_MS });

      // Lists have their markers in the real page.
      expect(
        await own
          .locator('ul.contains-task-list, ul')
          .last()
          .evaluate((list) => getComputedStyle(list).listStyleType),
      ).toBe('disc');

      // A table with a long cell: its narrow columns are not squeezed. A header
      // wraps only at its spaces, so one of a single word stays on one line,
      // where a cell that could break anywhere was wrapped a letter a line.
      // Measured on each header's own text, not on its cell: the cells of a
      // row share the row's height.
      const headers = await own
        .locator('table')
        .last()
        .evaluate((table) =>
          [...table.querySelectorAll('th')].map((header) => {
            const range = document.createRange();
            range.selectNodeContents(header);
            const lines = new Set([...range.getClientRects()].map((rect) => Math.round(rect.top)))
              .size;
            return { words: (header.textContent ?? '').trim().split(/\s+/).length, lines };
          }),
        );
      expect(headers).toHaveLength(3);
      for (const { words, lines } of headers) {
        expect(lines).toBeLessThanOrEqual(words);
      }

      // A web link has the codicon of VS Code beside it. It shows where the
      // link leads, a way to copy it, and the ways to open it.
      const link = own.getByTestId('link').filter({ hasText: 'the server' });
      expect(await link.getAttribute('title')).toBe(linkUrl);
      await own.locator('[data-testid="link-actions"] .codicon-link-external').waitFor({
        timeout: UI_TIMEOUT_MS,
      });
      await own.getByTestId('link-actions').click();
      const linkPopover = view.getByTestId('link-popover');
      await linkPopover.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      expect(await view.getByTestId('link-address').textContent()).toBe(linkUrl);
      expect(
        await view
          .getByTestId('link-address')
          .evaluate((address) => getComputedStyle(address).userSelect),
      ).toBe('all');
      await view.getByTestId('link-copy').click();
      await view
        .getByTestId('link-copy')
        .filter({ hasText: 'Copied' })
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(await view.getByTestId('link-open').textContent()).toBe('Open');

      // Open in VS Code: its own browser, beside the conversation.
      await view.getByTestId('link-open-in-vs-code').click();
      await linkPopover.waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
      // Its tab is named after the page it shows.
      const browserTab = running.page
        .locator('.editor-group-container .tab')
        .filter({ hasText: /Simple Browser|127\.0\.0\.1/ })
        .first();
      await browserTab.waitFor({ timeout: UI_TIMEOUT_MS });

      // A right click on the link gives the page's menu, not the copy and paste
      // of the workbench.
      await link.click({ button: 'right' });
      const linkMenu = view.getByTestId('link-menu');
      await linkMenu.waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
      expect(await linkMenu.getByRole('menuitem').allTextContents()).toEqual([
        'Open',
        'Open in VS Code',
        'Copy link',
      ]);
      await linkMenu.getByTestId('link-menu-copy').click();
      await linkMenu.waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });

      // A page keeps its place while another is shown: a draft survives a visit
      // to the sessions.
      await view.getByTestId('composer-input').fill('A draft that stays');
      await showPage(view, 'narrow-sessions', 'narrow-sessions-page');
      await view.getByTestId('narrow-main').waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
      await showPage(view, 'narrow-conversation', 'narrow-main');
      expect(await view.getByTestId('composer-input').inputValue()).toBe('A draft that stays');
      await view.getByTestId('composer-input').fill('');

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
      await showPage(view, 'narrow-connection', 'narrow-connection-page');
      await view
        .locator('[data-testid^="connection-saved-"]')
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.locator('[data-testid^="connection-saved-"]').first().click();
      await view
        .locator('[data-testid="connection-indicator"][data-state="connected"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await showPage(view, 'narrow-conversation', 'narrow-main');
      await view
        .getByTestId('narrow-connection-page')
        .waitFor({ state: 'hidden', timeout: UI_TIMEOUT_MS });
      await showPage(view, 'narrow-sessions', 'narrow-sessions-page');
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
        await showPage(view, 'narrow-sessions', 'narrow-sessions-page');
        await view.getByTestId('sessions-empty').waitFor({ timeout: UI_TIMEOUT_MS });
      } finally {
        await running.close();
        lanServer.close();
      }
    },
  );

  it.runIf(!PACKAGED)(
    'serves the page from the development server, and a change to a stylesheet reaches the open page',
    async () => {
      // What a person does who runs `npm run dev` and opens the window: the
      // page comes from the server, and an edit shows without a build and
      // without a reload. The stylesheet is one of the shared UI, to show that
      // a change there reaches the page too.
      const server = await startPageServer();
      const stylesheet = path.join(
        packageRoot,
        '..',
        '..',
        'packages',
        'frontend-web-ui',
        'src',
        'markdown',
        'markdown.css',
      );
      const original = readFileSync(stylesheet, 'utf8');
      let running: RunningVSCode | undefined;
      try {
        running = await launchVSCode(createProfile('live'), {
          CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER: server.address,
        });
        await openCrystalLattice(running, 120_000);
        const view = await findWebview(running);
        // The first time, the page is transformed by the server as it is asked
        // for: a little longer than the built page takes.
        await view.locator('#root > *').first().waitFor({ timeout: 120_000 });

        // The page was loaded from the server, and from nowhere else over
        // the network.
        const sources = await view.evaluate(() =>
          performance.getEntriesByType('resource').map((entry) => entry.name),
        );
        expect(sources).toContain(`${server.address}/main.tsx`);
        expect(
          sources
            .filter((name) => /^https?:/.test(name))
            .every((name) => name.startsWith(server.address)),
        ).toBe(true);

        // A mark on the page. It is still there after the change, which says
        // that the page was not loaded again.
        await view.evaluate(() => {
          (window as unknown as { mark: string }).mark = 'kept';
        });
        writeFileSync(
          stylesheet,
          `${original}\n/* A change while the page is open. */\n:root {\n  --cl-live-page-probe: ready;\n}\n`,
        );
        await expect
          .poll(
            () =>
              view.evaluate(() =>
                getComputedStyle(document.documentElement)
                  .getPropertyValue('--cl-live-page-probe')
                  .trim(),
              ),
            { timeout: UI_TIMEOUT_MS },
          )
          .toBe('ready');
        expect(await view.evaluate(() => (window as unknown as { mark?: string }).mark)).toBe(
          'kept',
        );
      } finally {
        writeFileSync(stylesheet, original);
        await running?.close();
        await server.stop();
      }
    },
    240_000,
  );

  it('opens the UI in a tab of the editor area, once, and completes the core loop there', async () => {
    const running = await launchVSCode(createProfile('tab'));
    try {
      await openCrystalLattice(running);
      // As a person does: the button in the title bar of the view. In this VS Code
      // the view's own header is hidden and its title and buttons are merged
      // into the bar at the top of the side bar; the pointer moves there first,
      // as it would for a person.
      const button = running.page
        .locator('a[aria-label="Crystal Lattice: Open in Editor Tab"]')
        .first();
      const buttonBox = await button.boundingBox();
      expect(buttonBox).not.toBeNull();
      expect(buttonBox!.width).toBeGreaterThan(0);
      await running.page.mouse.move(buttonBox!.x - 60, buttonBox!.y + buttonBox!.height / 2);
      await running.page.mouse.click(
        buttonBox!.x + buttonBox!.width / 2,
        buttonBox!.y + buttonBox!.height / 2,
      );
      // The pointer moves away, as a person's would. Left on the button, it
      // keeps the button's tooltip up, over the top of the tab.
      const away = await running.page.evaluate(() => [innerWidth / 2, innerHeight * 0.6]);
      await running.page.mouse.move(away[0], away[1]);
      await running.page.waitForTimeout(800);
      let tab = await findEditorTab(running);

      // It is a tab of the editor area, with the extension's title.
      await running.page
        .locator('.editor-group-container .tab', { hasText: 'Crystal Lattice' })
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      const locations: PageLocation[] = [];
      for (const frame of await pageHasTheView(running)) {
        locations.push(await pageLocation(frame));
      }
      expect(locations.sort()).toEqual(['editor', 'side bar']);

      // There is one tab. Another editor goes in front of it; the command, the
      // other way to open the UI, shows the tab that exists instead of opening
      // another. With the view in the side bar, that makes two pages that hold
      // the UI.
      expect(await runCommand(running, 'File: New Untitled Text File')).toBe(true);
      await running.page
        .locator('.editor-group-container .tab.active', { hasText: 'Untitled' })
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect(await runCommand(running, 'Crystal Lattice: Open in Editor Tab')).toBe(true);
      await running.page
        .locator('.editor-group-container .tab.active', { hasText: 'Crystal Lattice' })
        .first()
        .waitFor({ timeout: UI_TIMEOUT_MS });
      expect((await pageHasTheView(running)).length).toBe(2);
      tab = await findEditorTab(running);

      // The tab's page is on its own: it starts without a connection, and
      // connects for itself. The view in the side bar stays as it was.
      const { host, port } = serverAddress();
      await connectIn(tab, host, port);
      await tab.getByTestId('new-session-action').click();
      await tab.getByTestId('conversation-view').waitFor({ timeout: UI_TIMEOUT_MS });
      await tab.getByTestId('composer-input').fill('Hello from the editor tab');
      await tab.getByTestId('composer-send').click();
      await tab
        .locator('[data-testid="message-0"]')
        .getByText('Hello from the editor tab')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await tab
        .locator('[data-testid="message-1"][data-role="assistant"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });

      const pages = await pageHasTheView(running);
      const sideView = pages.find((frame) => frame !== tab);
      expect(sideView).toBeDefined();
      expect(await sideView!.getByTestId('conversation-view').count()).toBe(0);
    } finally {
      await running.close();
    }
  });

  it('connects by itself to the server that runs for the workspace', async () => {
    // A server for the workspace, as far as the page can tell.
    const answers: Record<string, string> = {
      '/api/hello': '{}',
      '/agents': '{"agents":[],"agent_descriptors":[]}',
      '/sessions': '{"sessions":[]}',
    };
    const server = createServer((request, response) => {
      const url = (request.url ?? '').split('?')[0];
      const body = answers[url];
      response.statusCode = body === undefined ? 404 : 200;
      response.setHeader('content-type', 'application/json');
      response.end(body ?? '{"detail":"not here"}');
    });
    await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
    const port = (server.address() as { port: number }).port;

    const running = await launchVSCode(createProfile('auto'));
    try {
      // The workspace's own port, where the command line keeps it.
      const crystal = path.join(running.workspace, '.crystal');
      mkdirSync(crystal, { recursive: true });
      writeFileSync(path.join(crystal, 'profile.json'), JSON.stringify({ port }));

      await openCrystalLattice(running);
      const view = await findWebview(running);
      // Connected, with no Connect pressed.
      await view
        .locator('[data-testid="connection-indicator"][data-state="connected"]')
        .waitFor({ timeout: UI_TIMEOUT_MS });
      await view.getByTestId('narrow-main').waitFor({ state: 'visible', timeout: UI_TIMEOUT_MS });
    } finally {
      await running.close();
      server.close();
    }
  }, 120_000);
});
