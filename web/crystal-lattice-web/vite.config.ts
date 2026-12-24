import { fileURLToPath, URL } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

import { contentSecurityPolicyPlugin } from './build/contentSecurityPolicy.ts';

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

export default defineConfig(() => {
  // The server sends no CORS headers, so a development page cannot call it on
  // another origin. The dev server proxies the API paths instead, which keeps
  // requests same-origin: connect the UI to the dev server's own address.
  const upstream = process.env.CRYSTAL_LATTICE_DEV_API ?? 'http://127.0.0.1:8080';

  return {
    // A relative base lets the built bundle be served from any origin or path.
    base: './',
    plugins: [react(), tailwindcss(), contentSecurityPolicyPlugin()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      proxy: Object.fromEntries(
        API_PATH_PREFIXES.map((prefix) => [prefix, { target: upstream, changeOrigin: true }]),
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
