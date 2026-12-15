import { fileURLToPath, URL } from 'node:url';

import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  test: {
    // A DOM is added by the setup file; fetch, abort controllers, and timers
    // stay Node's so requests reach a real server.
    environment: 'node',
    include: ['src/integration/**/*.integration.test.{ts,tsx}'],
    setupFiles: ['./src/integration/domSetup.ts'],
    testTimeout: 90000,
    hookTimeout: 90000,
    fileParallelism: false,
  },
});
