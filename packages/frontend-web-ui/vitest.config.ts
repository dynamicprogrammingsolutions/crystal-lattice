import { fileURLToPath, URL } from 'node:url';

import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: {
      // Mirrors the TypeScript path mapping so the shadcn CLI's alias also works in tests.
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    // Real-backend tests need Node's fetch; they have their own configuration.
    exclude: ['src/integration/**', 'node_modules/**'],
  },
});
