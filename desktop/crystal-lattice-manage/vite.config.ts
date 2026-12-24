import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// The window loads its files from the application, not from a server, so
// asset addresses are relative to the page.
export default defineConfig({
  plugins: [react()],
  base: './',
  clearScreen: false,
  server: { port: 1420, strictPort: true },
  build: { target: 'es2022', outDir: 'dist', emptyOutDir: true },
});
