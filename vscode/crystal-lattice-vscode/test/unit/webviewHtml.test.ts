import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';

import { createNonce, readWebviewAssets, renderWebviewPage } from '../../src/webviewHtml';

const temporaryDirectories: string[] = [];

afterEach(() => {
  for (const directory of temporaryDirectories.splice(0)) {
    rmSync(directory, { recursive: true, force: true });
  }
});

describe('the page of the webview', () => {
  const page = renderWebviewPage({
    scriptUri: 'https://file+.vscode-resource.vscode-cdn.net/c:/ext/dist/webview/assets/index.js',
    styleUri: 'https://file+.vscode-resource.vscode-cdn.net/c:/ext/dist/webview/assets/index.css',
    cspSource: 'https://file+.vscode-resource.vscode-cdn.net',
    nonce: 'the-nonce',
  });

  it('admits one script, by its nonce, and nothing from the network', () => {
    const policy = /http-equiv="Content-Security-Policy" content="([^"]*)"/.exec(page)?.[1] ?? '';
    expect(policy).toContain("default-src 'none'");
    expect(policy).toContain("script-src 'nonce-the-nonce'");
    expect(policy).toContain(
      "style-src https://file+.vscode-resource.vscode-cdn.net 'unsafe-inline'",
    );
    // No directive lets the page connect anywhere: the page reaches VS Code by messages only.
    expect(policy).not.toContain('connect-src');
  });

  it('references the script and the stylesheet through webview URIs, and gives the script its nonce', () => {
    expect(page).toMatch(
      /<script type="module" src="https:\/\/file\+\.vscode-resource\.vscode-cdn\.net\/c:\/ext\/dist\/webview\/assets\/index\.js" nonce="the-nonce"><\/script>/,
    );
    expect(page).toMatch(
      /<link rel="stylesheet" href="https:\/\/file\+\.vscode-resource\.vscode-cdn\.net\/c:\/ext\/dist\/webview\/assets\/index\.css">/,
    );
    expect(page).toContain('<div id="root"></div>');
    // No script is inline.
    expect(page.replace(/<script [^>]*><\/script>/g, '')).not.toContain('<script');
  });

  it('has no stylesheet reference when the build made none', () => {
    const withoutStyles = renderWebviewPage({
      scriptUri: 'https://example.invalid/index.js',
      styleUri: null,
      cspSource: 'https://example.invalid',
      nonce: 'n',
    });
    expect(withoutStyles).not.toContain('<link');
  });

  it('gives each page a nonce of its own', () => {
    expect(createNonce()).not.toBe(createNonce());
    expect(createNonce()).toMatch(/^[A-Za-z0-9+/=]{16,}$/);
  });

  it("reads the page's files from the manifest of the build", () => {
    const directory = mkdtempSync(path.join(tmpdir(), 'crystal-lattice-webview-'));
    temporaryDirectories.push(directory);
    mkdirSync(path.join(directory, '.vite'));
    writeFileSync(
      path.join(directory, '.vite', 'manifest.json'),
      JSON.stringify({
        'index.html': { file: 'assets/index-abc.js', css: ['assets/index-abc.css'], isEntry: true },
        'chunk.js': { file: 'assets/chunk-def.js' },
      }),
    );

    expect(readWebviewAssets(directory)).toEqual({
      script: 'assets/index-abc.js',
      stylesheet: 'assets/index-abc.css',
    });

    writeFileSync(
      path.join(directory, '.vite', 'manifest.json'),
      JSON.stringify({ 'chunk.js': { file: 'assets/chunk-def.js' } }),
    );
    expect(() => readWebviewAssets(directory)).toThrow('no entry');
  });
});

describe('the page of the webview, served by a development server', () => {
  const server = 'http://127.0.0.1:5174';
  const page = renderWebviewPage({
    scriptUri: '',
    styleUri: null,
    cspSource: 'https://file+.vscode-resource.vscode-cdn.net',
    nonce: 'the-nonce',
    devServer: server,
  });
  const policy = /http-equiv="Content-Security-Policy" content="([^"]*)"/.exec(page)?.[1] ?? '';
  const directive = (name: string): string =>
    policy.split('; ').find((part) => part.startsWith(`${name} `)) ?? '';

  it('admits the server, and only it: what it serves, and the one connection that carries its updates', () => {
    expect(directive('default-src')).toBe("default-src 'none'");
    expect(directive('script-src')).toBe(`script-src 'nonce-the-nonce' ${server}`);
    expect(directive('style-src')).toBe(
      `style-src ${server} https://file+.vscode-resource.vscode-cdn.net 'unsafe-inline'`,
    );
    // Fonts also arrive as data addresses, in the page's own stylesheet: the
    // mathematics fonts. No network is opened by it.
    expect(directive('font-src')).toBe(
      `font-src ${server} https://file+.vscode-resource.vscode-cdn.net data:`,
    );
    // The page's only connection is the server's socket: it still reaches its
    // agent server through the extension host, by messages.
    expect(directive('connect-src')).toBe('connect-src ws://127.0.0.1:5174');
  });

  it('loads the page from the server: its client, the preamble of the refresh with the nonce, and the entry', () => {
    expect(page).toContain(`<script type="module" src="${server}/@vite/client"></script>`);
    expect(page).toContain(`<script type="module" src="${server}/main.tsx"></script>`);
    const preamble =
      /<script type="module" nonce="the-nonce">([\s\S]*?)<\/script>/.exec(page)?.[1] ?? '';
    expect(preamble).toContain('injectIntoGlobalHook(window)');
    expect(preamble).toContain('__vite_plugin_react_preamble_installed__ = true');
    // Nothing of the build is referenced.
    expect(page).not.toMatch(/src="https:\/\/file\+/);
  });

  it('refuses a server that is not loopback, by its address and port', () => {
    for (const address of [
      'http://localhost:5174',
      'https://127.0.0.1:5174',
      'http://127.0.0.1',
      'http://127.0.0.1:5174/some/path',
      'http://192.168.1.2:5174',
    ]) {
      expect(() =>
        renderWebviewPage({
          scriptUri: '',
          styleUri: null,
          cspSource: 'https://file+.vscode-resource.vscode-cdn.net',
          nonce: 'the-nonce',
          devServer: address,
        }),
      ).toThrow(/http:\/\/127\.0\.0\.1:<port>/);
    }
  });

  it('keeps the built page as it was while no server is set', () => {
    const built = renderWebviewPage({
      scriptUri: 'https://file+.vscode-resource.vscode-cdn.net/c:/ext/dist/webview/assets/index.js',
      styleUri: null,
      cspSource: 'https://file+.vscode-resource.vscode-cdn.net',
      nonce: 'the-nonce',
    });
    expect(built).not.toContain('127.0.0.1');
    expect(built).not.toContain('@vite');
    expect(built).not.toContain('connect-src');
    expect(built.match(/<script/g)).toHaveLength(1);
  });
});

describe('the server of the workspace in the page', () => {
  const base = {
    scriptUri: 'https://file.vscode-cdn.net/script.js',
    styleUri: null,
    cspSource: 'https://file.vscode-cdn.net',
    nonce: 'n0nce',
  };
  const script = 'window.__CRYSTAL_LATTICE_WORKSPACE_SERVER__ = {"host":"127.0.0.1","port":9000};';

  it("is written into the built page, by its nonce, before the page's script", () => {
    const html = renderWebviewPage({ ...base, workspaceServer: { host: '127.0.0.1', port: 9000 } });
    const at = html.indexOf(`<script nonce="n0nce">${script}</script>`);
    expect(at).toBeGreaterThan(-1);
    expect(at).toBeLessThan(html.indexOf(`<script type="module" src="${base.scriptUri}"`));
  });

  it('is written into the page of the development server too', () => {
    const html = renderWebviewPage({
      ...base,
      devServer: 'http://127.0.0.1:5174',
      workspaceServer: { host: '127.0.0.1', port: 9000 },
    });
    expect(html).toContain(`<script nonce="n0nce">${script}</script>`);
  });

  it('is not written when no server was found', () => {
    const html = renderWebviewPage(base);
    expect(html).not.toContain('__CRYSTAL_LATTICE_WORKSPACE_SERVER__');
  });
});

describe('the bridge the extension offers, written into the page', () => {
  const base = {
    scriptUri: 'https://file+.vscode-resource.vscode-cdn.net/dist/webview/assets/index.js',
    styleUri: null,
    cspSource: 'https://file+.vscode-resource.vscode-cdn.net',
    nonce: 'n0nce',
  };
  const bridge = {
    bridgeUrl: 'wss://bridge.test/ws/websocket',
    clientId: 'installation-1',
    returnAddress: 'vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in',
  };

  it("is written by its nonce, before the page's script, with its three fields", () => {
    const html = renderWebviewPage({ ...base, bridge });
    const script =
      '<script nonce="n0nce">window.__CRYSTAL_LATTICE_BRIDGE__ = {"bridgeUrl":"wss://bridge.test/ws/websocket","clientId":"installation-1","returnAddress":"vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in"};</script>';
    const at = html.indexOf(script);
    expect(at).toBeGreaterThan(-1);
    expect(at).toBeLessThan(html.indexOf(`<script type="module" src="${base.scriptUri}"`));
  });

  it('is not written when the extension offers no bridge', () => {
    expect(renderWebviewPage(base)).not.toContain('__CRYSTAL_LATTICE_BRIDGE__');
  });

  it('escapes what could end the script early', () => {
    const html = renderWebviewPage({
      ...base,
      bridge: { ...bridge, clientId: '</script><script>x' },
    });
    expect(html).not.toContain('</script><script>x');
    expect(html).toContain('\\u003c/script>');
  });
});
