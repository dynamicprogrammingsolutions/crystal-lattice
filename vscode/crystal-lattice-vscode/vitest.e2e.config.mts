import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    // Each test launches the real VS Code and a real server.
    environment: 'node',
    include: ['test/e2e/**/*.e2e.test.ts'],
    testTimeout: 600000,
    hookTimeout: 600000,
    fileParallelism: false,
  },
});
