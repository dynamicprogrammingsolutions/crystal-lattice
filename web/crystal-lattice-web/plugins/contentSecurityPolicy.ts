import type { Plugin } from 'vite';

/**
 * The content policy of the built page.
 *
 * The tokens of a bridge account live in this page's storage, so nothing
 * else may run here: scripts, and so frames, come from this origin alone, and
 * no object at all. Connections go to any `https` address, because the bridge
 * and its sign-in provider are the person's to choose, and to this machine.
 * Styles may be inline: the components set them, and a style cannot read a
 * token.
 *
 * The development page carries no policy here: its live reload needs more.
 */
export const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  "font-src 'self' data:",
  "connect-src 'self' https: http://localhost:* http://127.0.0.1:* ws://localhost:* ws://127.0.0.1:*",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ');

export const CONTENT_POLICY_META = `<meta http-equiv="Content-Security-Policy" content="${CONTENT_SECURITY_POLICY}" />`;

/** Puts the policy into the head of every page of a build, before anything else in it. */
export function contentSecurityPolicyPlugin(): Plugin {
  return {
    name: 'crystal-lattice:content-security-policy',
    apply: 'build',
    transformIndexHtml(html) {
      const head = html.indexOf('<head>');
      if (head < 0) {
        this.warn('the page has no <head>: the content policy was not added');
        return html;
      }
      const at = head + '<head>'.length;
      return `${html.slice(0, at)}\n    ${CONTENT_POLICY_META}${html.slice(at)}`;
    },
  };
}
