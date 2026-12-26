import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';

/** The files of the built page, as the build's manifest names them. */
export interface WebviewAssets {
  /** The script of the page, relative to the webview's directory. */
  script: string;
  /** The stylesheet of the page, when the build made one. */
  stylesheet: string | null;
}

/**
 * Reads the page's files from the manifest of the webview build.
 *
 * VS Code does not serve the build's folder, so the page cannot use the
 * built `index.html`: its relative references would resolve against the
 * webview's own origin. The extension composes the page instead, with every
 * reference turned into a webview URI.
 */
export function readWebviewAssets(webviewDirectory: string): WebviewAssets {
  interface ManifestEntry {
    file: string;
    css?: string[];
    isEntry?: boolean;
  }
  const manifestPath = path.join(webviewDirectory, '.vite', 'manifest.json');
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8')) as Record<string, ManifestEntry>;
  const entry = Object.values(manifest).find((candidate) => candidate.isEntry);
  if (!entry) {
    throw new Error(`The webview build has no entry in ${manifestPath}.`);
  }
  return { script: entry.file, stylesheet: entry.css?.[0] ?? null };
}

export interface WebviewPageOptions {
  /** A webview URI of the page's script. */
  scriptUri: string;
  /** A webview URI of the page's stylesheet, when there is one. */
  styleUri: string | null;
  /** The source the policy admits for the extension's own files: `webview.cspSource`. */
  cspSource: string;
  /** The nonce of the page's script. */
  nonce: string;
  /**
   * Where a development server serves the page, as `http://127.0.0.1:5174`,
   * in place of the built files. Then the page takes its script from there
   * and keeps one connection open, for the server's updates. Development
   * only: the packaged page never sets it.
   */
  devServer?: string;
  /**
   * The server that runs for the workspace, when the extension found one.
   * The page connects to it by itself. Nothing is written when it is absent.
   */
  workspaceServer?: { host: string; port: number };
  /**
   * The bridge the extension offers, when it offers one: its address, this
   * installation as the bridge knows it, and where the sign-in returns to.
   * The page then offers the bridge's account. Nothing is written when absent.
   */
  bridge?: { bridgeUrl: string; clientId: string; returnAddress: string };
}

/** A development server of the page: loopback only, so that the policy can name it. */
const DEV_SERVER = /^http:\/\/127\.0\.0\.1:\d{1,5}$/;

/**
 * Composes the page of the webview.
 *
 * The policy admits the extension's own files for styles, images, and fonts;
 * inline style attributes, which React writes; one script, by its nonce; and
 * no network connection. The page talks to the extension host by messages.
 *
 * While a development server serves the page, it admits that server, and
 * only it: for what the server sends, and for the one connection that
 * carries its updates. Vite does not write the page in development, so its
 * client and the preamble of React's refresh are written here.
 */
export function renderWebviewPage(options: WebviewPageOptions): string {
  // The page reads the server of the workspace, and the bridge the extension
  // offers, before it starts.
  const state =
    workspaceServerScript(options.workspaceServer, options.nonce) +
    bridgeScript(options.bridge, options.nonce);
  if (options.devServer === undefined) {
    const stylesheet =
      options.styleUri === null ? '' : `<link rel="stylesheet" href="${options.styleUri}">`;
    return page(
      [
        "default-src 'none'",
        `style-src ${options.cspSource} 'unsafe-inline'`,
        `img-src ${options.cspSource} data:`,
        // The mathematics fonts arrive as data addresses in the page's own stylesheet.
        `font-src ${options.cspSource} data:`,
        `script-src 'nonce-${options.nonce}'`,
      ],
      stylesheet,
      `${state}<script type="module" src="${options.scriptUri}" nonce="${options.nonce}"></script>`,
    );
  }
  const server = options.devServer;
  if (!DEV_SERVER.test(server)) {
    throw new Error(
      `The development server of the page must be http://127.0.0.1:<port>; got "${server}".`,
    );
  }
  return page(
    [
      "default-src 'none'",
      `style-src ${server} ${options.cspSource} 'unsafe-inline'`,
      `img-src ${server} ${options.cspSource} data:`,
      `font-src ${server} ${options.cspSource} data:`,
      `script-src 'nonce-${options.nonce}' ${server}`,
      `connect-src ${server.replace(/^http/, 'ws')}`,
    ],
    '',
    [
      `${state}<script type="module" src="${server}/@vite/client"></script>`,
      // What the React plugin writes into a page it serves itself.
      `<script type="module" nonce="${options.nonce}">
        import RefreshRuntime from "${server}/@react-refresh";
        RefreshRuntime.injectIntoGlobalHook(window);
        window.$RefreshReg$ = () => {};
        window.$RefreshSig$ = () => (type) => type;
        window.__vite_plugin_react_preamble_installed__ = true;
      </script>`,
      `<script type="module" src="${server}/main.tsx"></script>`,
    ].join('\n    '),
  );
}

/**
 * The script that tells the page the server of the workspace. It runs before
 * the page's own script, and only when a server was found. The address is
 * the extension host's, made of a host and a port; `<` is escaped anyway.
 */
export function workspaceServerScript(
  server: { host: string; port: number } | undefined,
  nonce: string,
): string {
  if (server === undefined) {
    return '';
  }
  const address = JSON.stringify({ host: server.host, port: server.port }).replace(/</g, '\\u003c');
  return `<script nonce="${nonce}">window.__CRYSTAL_LATTICE_WORKSPACE_SERVER__ = ${address};</script>`;
}

/**
 * The bridge the extension offers, written before the page's own script, and
 * only when the extension offers one. Its three fields are the host's, read
 * from its own configuration; `<` is escaped anyway.
 */
export function bridgeScript(
  bridge: { bridgeUrl: string; clientId: string; returnAddress: string } | undefined,
  nonce: string,
): string {
  if (bridge === undefined) {
    return '';
  }
  const configuration = JSON.stringify({
    bridgeUrl: bridge.bridgeUrl,
    clientId: bridge.clientId,
    returnAddress: bridge.returnAddress,
  }).replace(/</g, '\\u003c');
  return `<script nonce="${nonce}">window.__CRYSTAL_LATTICE_BRIDGE__ = ${configuration};</script>`;
}

/** One page: the policy, what goes in the head besides it, and the scripts. */
function page(policy: string[], head: string, scripts: string): string {
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="${policy.join('; ')}">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    ${head}
    <title>Crystal Lattice</title>
  </head>
  <body>
    <div id="root"></div>
    ${scripts}
  </body>
</html>
`;
}

/** A fresh nonce for one page. */
export function createNonce(): string {
  return randomBytes(16).toString('base64');
}
