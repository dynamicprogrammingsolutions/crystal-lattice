import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// The page of the webview. VS Code does not serve this folder: the extension
// reads the build's manifest and composes the page with webview URIs.
export default defineConfig({
  root: 'src/webview',
  base: './',
  plugins: [react(), tailwindcss()],
  build: {
    outDir: '../../dist/webview',
    emptyOutDir: true,
    manifest: true,
    rollupOptions: {
      input: 'src/webview/index.html',
    },
  },
});
