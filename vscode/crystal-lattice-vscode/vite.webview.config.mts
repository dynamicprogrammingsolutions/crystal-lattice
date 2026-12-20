import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// The page of the webview. VS Code does not serve this folder: the extension
// reads the build's manifest and composes the page with webview URIs.
// 5174 by default. A run that shares the machine with another one (the
// end-to-end test does, with a person's own server) moves it with
// CRYSTAL_LATTICE_PAGE_SERVER_PORT.
const port = Number(process.env.CRYSTAL_LATTICE_PAGE_SERVER_PORT ?? 5174);

export default defineConfig({
  root: 'src/webview',
  base: './',
  plugins: [react(), tailwindcss()],
  // Development: the page is served to the webview by this server, at an
  // address the page's policy can name. Not `localhost`: in a webview it can
  // resolve to the IPv6 address while this server listens on the IPv4 one.
  server: {
    host: '127.0.0.1',
    port,
    strictPort: true,
    hmr: { host: '127.0.0.1', port },
    // The page is served to a webview, whose origin is not a local one; the
    // server answers it only with access enabled. It listens on loopback only.
    cors: true,
  },
  clearScreen: false,
  build: {
    outDir: '../../dist/webview',
    emptyOutDir: true,
    manifest: true,
    rollupOptions: {
      input: 'src/webview/index.html',
    },
  },
});
