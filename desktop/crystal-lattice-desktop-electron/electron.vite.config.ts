import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, externalizeDepsPlugin } from 'electron-vite';
import { resolve } from 'node:path';

export default defineConfig({
  // The application process: window, menu, renderer loading, and the request
  // and external-link handlers.
  main: {
    // The shared SDK ships as TypeScript sources, so it is bundled in rather
    // than loaded from `node_modules` at runtime.
    plugins: [externalizeDepsPlugin({ exclude: ['@crystal-lattice/frontend-sdk'] })],
    build: {
      rollupOptions: {
        input: { index: resolve(__dirname, 'electron/main.ts') },
      },
    },
  },
  // The bridge between the renderer and the application process.
  preload: {
    plugins: [externalizeDepsPlugin()],
    build: {
      rollupOptions: {
        input: { index: resolve(__dirname, 'electron/preload.ts') },
      },
    },
  },
  // The shared UI, built like the Web shell builds it.
  renderer: {
    root: '.',
    build: {
      rollupOptions: {
        input: { index: resolve(__dirname, 'index.html') },
      },
    },
    plugins: [react(), tailwindcss()],
  },
});
