import { request as httpRequest } from 'node:http';
import { fileURLToPath, URL } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';
import type { Plugin } from 'vite';

import { contentSecurityPolicyPlugin } from './plugins/contentSecurityPolicy.ts';

/** The chunk each library goes to, by its name in `node_modules`. */
const CHUNK_FOR_LIBRARY = {
  math: /node_modules\/(?:katex)\//,
  highlight: /node_modules\/(?:highlight\.js|lowlight|fault|devlop)\//,
  markdown:
    /node_modules\/(?:react-markdown|remark-|rehype-|micromark|mdast-|hast-|unist-|unified|vfile|property-information|space-separated-tokens|comma-separated-tokens|web-namespaces|zwitch|bail|is-plain-obj|trough|decode-named-character-reference|character-entities|longest-streak|ccount|markdown-table|html-void-elements|html-url-attributes|html-escaper|parse-entities|@types\/(?:hast|unist|mdast|prop-types|unified|vfile|react)|@ungap\/.*?)\//,
  react: /node_modules\/(?:react|react-dom|scheduler)\//,
};

/** The path prefixes the shared SDK uses to talk to a server. */
const API_PATH_PREFIXES = ['/agents', '/application', '/events', '/server', '/sessions', '/api'];

/** Whether anything answers at an address; a question of presence alone. */
function answersAt(url: URL): Promise<boolean> {
  return new Promise((resolve) => {
    const request = httpRequest(url, { method: 'GET', timeout: 1500 }, (response) => {
      response.resume();
      resolve(true);
    });
    request.once('timeout', () => {
      request.destroy();
      resolve(false);
    });
    request.once('error', () => resolve(false));
    request.end();
  });
}

/**
 * Says at start where the API is forwarded, and whether anything answers
 * there. A server picks its own port unless it is given one, so the default
 * address is often not where the server is, and the page can then only say
 * that it could not connect.
 */
function devApiNote(upstream: URL, configured: boolean): Plugin {
  return {
    name: 'crystal-lattice:dev-api-note',
    apply: 'serve',
    configureServer(server) {
      const { logger } = server.config;
      void answersAt(upstream).then((answered) => {
        const from = configured
          ? `API forwarded to ${upstream.origin}`
          : `API forwarded to ${upstream.origin} (CRYSTAL_LATTICE_DEV_API is not set)`;
        if (answered) {
          logger.info(from);
        } else {
          logger.warn(
            `${from}: nothing answers there now. A server prints its address when it starts; its port is its own unless --port is given.`,
          );
        }
      });
    },
  };
}

export default defineConfig(() => {
  // The server sends no CORS headers, so a development page cannot call it on
  // another origin. The dev server proxies the API paths instead, which keeps
  // requests same-origin: connect the UI to the dev server's own address.
  const configured = process.env.CRYSTAL_LATTICE_DEV_API !== undefined;
  const upstream = new URL(process.env.CRYSTAL_LATTICE_DEV_API ?? 'http://127.0.0.1:8080');

  return {
    // A relative base lets the built bundle be served from any origin or path.
    base: './',
    plugins: [
      react(),
      tailwindcss(),
      contentSecurityPolicyPlugin(),
      devApiNote(upstream, configured),
    ],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      proxy: Object.fromEntries(
        API_PATH_PREFIXES.map((prefix) => [prefix, { target: upstream.href, changeOrigin: true }]),
      ),
    },
    build: {
      outDir: 'dist',
      emptyOutDir: true,
      rollupOptions: {
        output: {
          // The libraries leave together, by what they are: each chunk is
          // cached on its own, and none is large enough to warn about.
          manualChunks(id) {
            if (!id.includes('node_modules')) {
              return undefined;
            }
            const entry = Object.entries(CHUNK_FOR_LIBRARY).find(([, pattern]) => pattern.test(id));
            return entry === undefined ? undefined : entry[0];
          },
        },
      },
    },
  };
});
