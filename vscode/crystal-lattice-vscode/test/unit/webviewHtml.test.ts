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
