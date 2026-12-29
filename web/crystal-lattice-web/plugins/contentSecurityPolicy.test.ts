import { describe, expect, it, vi } from 'vitest';

import { CONTENT_SECURITY_POLICY, contentSecurityPolicyPlugin } from './contentSecurityPolicy';
import type { Plugin } from 'vite';

/** The hook of the plugin, as the function it is. */
const hookOf = (plugin: Plugin) =>
  plugin.transformIndexHtml as unknown as (
    this: { warn(message: string): void },
    html: string,
  ) => string;

const PAGE = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>Crystal Lattice</title>
  </head>
  <body>
    <div id="root"></div>
  </body>
</html>`;

function transform(html: string): string {
  const plugin = contentSecurityPolicyPlugin();
  const warn = vi.fn();
  const result = hookOf(plugin).call({ warn }, html);
  return result as string;
}

describe('the content policy of the built page', () => {
  it('is added to builds only, first in the head', () => {
    const plugin = contentSecurityPolicyPlugin();
    expect(plugin.apply).toBe('build');
    const page = transform(PAGE);
    const head = page.slice(page.indexOf('<head>') + '<head>'.length);
    expect(head.trimStart().startsWith('<meta http-equiv="Content-Security-Policy"')).toBe(true);
    expect(page.indexOf('Content-Security-Policy')).toBeLessThan(page.indexOf('<title>'));
    expect(page).toContain('<div id="root"></div>');
  });

  it('admits scripts from this origin only, no objects, and connections to https and this machine', () => {
    const directives = CONTENT_SECURITY_POLICY.split('; ').map((directive) =>
      directive.split(/\s+/),
    );
    const value = (name: string) => directives.find(([directive]) => directive === name)?.slice(1);
    expect(value('default-src')).toEqual(["'self'"]);
    expect(value('script-src')).toEqual(["'self'"]);
    expect(value('object-src')).toEqual(["'none'"]);
    expect(value('base-uri')).toEqual(["'self'"]);
    expect(CONTENT_SECURITY_POLICY).not.toMatch(/unsafe-eval/);
    // The bridge and its provider are the person's to choose.
    expect(value('connect-src')).toEqual([
      "'self'",
      'https:',
      'http://localhost:*',
      'http://127.0.0.1:*',
      'ws://localhost:*',
      'ws://127.0.0.1:*',
    ]);
    expect(value('img-src')).toEqual(["'self'", 'data:', 'blob:', 'https:']);
  });

  it('leaves a page without a head as it is, and says so', () => {
    const plugin = contentSecurityPolicyPlugin();
    const warn = vi.fn();
    const page = hookOf(plugin).call({ warn }, '<html><body></body></html>');
    expect(page).toBe('<html><body></body></html>');
    expect(warn).toHaveBeenCalledTimes(1);
  });
});
