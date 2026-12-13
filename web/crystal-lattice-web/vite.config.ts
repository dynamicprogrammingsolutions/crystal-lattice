import { fileURLToPath, URL } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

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
    plugins: [react(), tailwindcss()],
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
    },
  };
});
