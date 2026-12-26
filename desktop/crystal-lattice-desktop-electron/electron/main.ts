/// <reference types="electron-vite/node" />
import {
  BrowserWindow,
  Menu,
  app,
  ipcMain,
  net,
  protocol,
  safeStorage,
  session,
  shell,
} from 'electron';
import { spawn } from 'node:child_process';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

import {
  MessageRequestHandler,
  parseHttpUrl,
  type PageBridgeRequests,
} from '@crystal-lattice/frontend-sdk';

import { createDesktopBridgeService, type DesktopBridgeService } from './bridgeService';
import { safeStorageProtector } from './bridgeStore';
import {
  BRIDGE_CALL_CHANNEL,
  BRIDGE_CHANGED_CHANNEL,
  OPEN_EXTERNAL_CHANNEL,
  REQUEST_CHANNEL,
  REPLY_CHANNEL,
} from './channels';

const PRODUCT_NAME = 'Crystal Lattice';

/**
 * The renderer is served from an origin of its own. It is not the server's
 * origin, so the renderer never counts as same-origin with a server, and its
 * storage stays with the application across launches.
 */
const RENDERER_SCHEME = 'app';
const RENDERER_ORIGIN = `${RENDERER_SCHEME}://crystal-lattice`;

/** Set by the development tooling: the address of the dev server that serves the renderer. */
const rendererDevUrl = process.env.ELECTRON_RENDERER_URL;

/**
 * The bridge the application offers, when its build or its environment names
 * one. Without it the application connects to servers directly, as it always
 * did.
 */
const builtBridgeUrl = (import.meta.env as unknown as Record<string, string | boolean | undefined>)
  .MAIN_VITE_BRIDGE_URL;
const bridgeUrl =
  process.env.CRYSTAL_LATTICE_BRIDGE_URL ||
  (typeof builtBridgeUrl === 'string' ? builtBridgeUrl : undefined);

/**
 * How the sign-in page opens: in the system browser, unless the environment
 * names a command that opens it instead. That is for development and for the
 * tests, which must not open the user's own browser; the command receives
 * the address as its last argument.
 */
function signInOpener(): (url: string) => Promise<void> {
  const command = process.env.CRYSTAL_LATTICE_SIGN_IN_OPENER;
  if (!command) {
    return (url) => shell.openExternal(url);
  }
  const [program, ...args] = command.split(/\s+/).filter((part) => part !== '');
  return (url) =>
    new Promise<void>((resolve, reject) => {
      const child = spawn(program!, [...args, url], { stdio: 'ignore', detached: true });
      child.once('error', reject);
      child.once('spawn', () => {
        child.unref();
        resolve();
      });
    });
}

/** What the packaged renderer may load: its own files, and nothing from the network. */
const PACKAGED_CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  // Inline `style` attributes, which React writes. No script is ever inline.
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  // The mathematics fonts arrive as data addresses in the page's own stylesheet.
  "font-src 'self' data:",
  // The renderer makes no request of its own; requests travel over the bridge.
  "connect-src 'none'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join('; ');

/**
 * The development page comes from the dev server, which sends scripts inline
 * and reloads the page over a socket. This policy is applied to the dev
 * server's responses only; the packaged renderer never gets it.
 */
const DEVELOPMENT_CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self' ws://localhost:* ws://127.0.0.1:*",
  "object-src 'none'",
  "base-uri 'self'",
].join('; ');

protocol.registerSchemesAsPrivileged([
  { scheme: RENDERER_SCHEME, privileges: { standard: true, secure: true } },
]);

let mainWindow: BrowserWindow | null = null;
let requests: MessageRequestHandler | null = null;
/** The bridge's account in this process, when the application offers a bridge. */
let bridgeService: DesktopBridgeService | null = null;
/** The requests of the window's page through the bridge, made for a window and disposed with it. */
let bridgePage: PageBridgeRequests | null = null;

/** True for a message that came from the page of the application's own window, and not from a frame inside it. */
function isFromMainWindow(event: Electron.IpcMainEvent | Electron.IpcMainInvokeEvent): boolean {
  if (mainWindow === null || event.sender !== mainWindow.webContents) {
    return false;
  }
  return event.senderFrame?.routingId === event.sender.mainFrame.routingId;
}

/** Serves the built renderer from the application's own origin. */
function registerRendererProtocol(): void {
  const rendererDirectory = path.join(__dirname, '../renderer');

  protocol.handle(RENDERER_SCHEME, async (request) => {
    const relativePath = (() => {
      try {
        const { pathname } = new URL(request.url);
        return pathname === '/' ? 'index.html' : decodeURIComponent(pathname.slice(1));
      } catch {
        return null;
      }
    })();
    if (relativePath === null) {
      return new Response('Bad request', { status: 400 });
    }

    const filePath = path.resolve(rendererDirectory, relativePath);
    // Only files inside the renderer's directory are served.
    if (filePath !== rendererDirectory && !filePath.startsWith(rendererDirectory + path.sep)) {
      return new Response('Not found', { status: 404 });
    }

    const response = await net.fetch(pathToFileURL(filePath).toString());
    if (relativePath !== 'index.html') {
      return response;
    }
    const headers = new Headers(response.headers);
    headers.set('Content-Security-Policy', PACKAGED_CONTENT_SECURITY_POLICY);
    return new Response(response.body, { status: response.status, headers });
  });
}

function applyDevelopmentContentSecurityPolicy(): void {
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    const responseHeaders: Record<string, string | string[]> = { ...details.responseHeaders };
    responseHeaders['Content-Security-Policy'] = [DEVELOPMENT_CONTENT_SECURITY_POLICY];
    callback({ responseHeaders });
  });
}

/** Installs the handlers behind the bridge. Every message is checked for where it came from and what it asks for. */
function installBridge(): MessageRequestHandler {
  const handler = new MessageRequestHandler({
    fetchImpl: net.fetch as unknown as typeof fetch,
    // The bridge's requests take the transport that carries what they need.
    transports: bridgeService
      ? [
          {
            baseUrl: bridgeService.httpBaseUrl,
            transport: { request: (req) => bridgePageRequest(req) },
          },
        ]
      : [],
  });

  ipcMain.on(REQUEST_CHANNEL, (event, message: unknown) => {
    if (!isFromMainWindow(event)) {
      return;
    }
    const sender = event.sender;
    void handler.handle(message).then((reply) => {
      if (reply !== null && !sender.isDestroyed()) {
        sender.send(REPLY_CHANNEL, reply);
      }
    });
  });

  ipcMain.handle(BRIDGE_CALL_CHANNEL, (event, value: unknown) => {
    if (bridgeService === null || bridgePage === null || !isFromMainWindow(event)) {
      return { ok: false, error: 'Unknown call.' };
    }
    return bridgeService.call(value, bridgePage);
  });

  ipcMain.handle(OPEN_EXTERNAL_CHANNEL, async (event, url: unknown) => {
    // Only a web link opens, so the bridge cannot be used to launch something else.
    const target = parseHttpUrl(url);
    if (!isFromMainWindow(event) || target === null) {
      return false;
    }
    await shell.openExternal(target);
    return true;
  });

  return handler;
}

/** The application's menu: the standard menus of a desktop application on its platform. */
/** The window's page reaches a server through the bridge only while the window is there to use it. */
function bridgePageRequest(req: Parameters<PageBridgeRequests['requests']['request']>[0]) {
  return bridgePage === null
    ? Promise.reject(new Error('This page reaches no server through the bridge.'))
    : bridgePage.requests.request(req);
}

function setApplicationMenu(): void {
  const template: Electron.MenuItemConstructorOptions[] = [];
  if (process.platform === 'darwin') {
    template.push({ role: 'appMenu' });
  }
  template.push(
    { role: 'fileMenu' },
    { role: 'editMenu' },
    { role: 'viewMenu' },
    { role: 'windowMenu' },
  );
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

async function createWindow(): Promise<void> {
  const window = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 720,
    minHeight: 480,
    show: false,
    title: PRODUCT_NAME,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      // The bridge the application offers, read by the preload script for the page.
      additionalArguments: bridgeService
        ? [`--crystal-lattice-bridge=${JSON.stringify(bridgeService.configuration)}`]
        : [],
      // These are Electron's defaults. They are written out because the
      // security of the renderer rests on them.
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webviewTag: false,
    },
  });
  mainWindow = window;
  bridgePage?.dispose();
  bridgePage = bridgeService?.openPage() ?? null;

  // The application has one window, and no page decides to open another.
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  window.on('closed', () => {
    mainWindow = null;
    bridgePage?.dispose();
    bridgePage = null;
  });
  window.once('ready-to-show', () => window.show());

  if (rendererDevUrl) {
    await window.loadURL(rendererDevUrl);
  } else {
    await window.loadURL(`${RENDERER_ORIGIN}/index.html`);
  }
}

app.setName(PRODUCT_NAME);

app
  .whenReady()
  .then(async () => {
    if (rendererDevUrl) {
      applyDevelopmentContentSecurityPolicy();
    }
    registerRendererProtocol();
    if (bridgeUrl) {
      bridgeService = await createDesktopBridgeService({
        bridgeUrl,
        userDataPath: app.getPath('userData'),
        protector: safeStorageProtector(
          safeStorage,
          await safeStorage.isAsyncEncryptionAvailable(),
        ),
        open: signInOpener(),
        fetchImpl: net.fetch as unknown as typeof fetch,
        onChanged: (state) => {
          // The page reads the account as it changes; a window that is gone reads nothing.
          if (mainWindow !== null && !mainWindow.isDestroyed()) {
            mainWindow.webContents.send(BRIDGE_CHANGED_CHANNEL, state);
          }
        },
      });
    }
    requests = installBridge();
    setApplicationMenu();
    return createWindow();
  })
  .catch((error: unknown) => {
    console.error('Crystal Lattice could not start.', error);
    app.quit();
  });

app.on('activate', () => {
  // On macOS the application keeps running without its window; opening it again brings the window back.
  if (BrowserWindow.getAllWindows().length === 0) {
    void createWindow();
  }
});

app.on('window-all-closed', () => {
  // Nothing is left to answer to, so no request is kept running.
  requests?.dispose();
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
