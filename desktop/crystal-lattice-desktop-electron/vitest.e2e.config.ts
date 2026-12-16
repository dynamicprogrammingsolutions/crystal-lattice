import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    // Each test launches the real desktop application and a real server.
    environment: 'node',
    include: ['test/e2e/**/*.e2e.test.ts'],
    testTimeout: 240000,
    hookTimeout: 240000,
    fileParallelism: false,
  },
});
