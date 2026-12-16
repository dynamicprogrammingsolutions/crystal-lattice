import { BrowserWindow, Menu, app, ipcMain, net, protocol, session, shell } from 'electron';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

import { OPEN_EXTERNAL_CHANNEL, REQUEST_CHANNEL, REPLY_CHANNEL } from './channels';
import { MessageRequestHandler } from './transport';
import { parseHttpUrl } from './urlPolicy';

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

/** What the packaged renderer may load: its own files, and nothing from the network. */
const PACKAGED_CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  // Inline `style` attributes, which React writes. No script is ever inline.
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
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
  "font-src 'self'",
  "connect-src 'self' ws://localhost:* ws://127.0.0.1:*",
  "object-src 'none'",
  "base-uri 'self'",
].join('; ');

protocol.registerSchemesAsPrivileged([
  { scheme: RENDERER_SCHEME, privileges: { standard: true, secure: true } },
]);

let mainWindow: BrowserWindow | null = null;
let requests: MessageRequestHandler | null = null;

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
  const handler = new MessageRequestHandler({ fetchImpl: net.fetch as unknown as typeof fetch });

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
      // These are Electron's defaults. They are written out because the
      // security of the renderer rests on them.
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webviewTag: false,
    },
  });
  mainWindow = window;

  // The application has one window, and no page decides to open another.
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  window.on('closed', () => {
    mainWindow = null;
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
  .then(() => {
    if (rendererDevUrl) {
      applyDevelopmentContentSecurityPolicy();
    }
    registerRendererProtocol();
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
