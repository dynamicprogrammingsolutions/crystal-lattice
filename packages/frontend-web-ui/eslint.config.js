import js from '@eslint/js';
import { defineConfig, globalIgnores } from 'eslint/config';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default defineConfig([
  globalIgnores(['dist', 'node_modules']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
    ],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    rules: {
      // The `@` alias exists for the component-library CLI. Each shell resolves it
      // against its own sources, so an alias import in this package breaks there.
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['@/*'],
              message:
                'Package sources use relative imports. The `@` alias does not resolve outside this package.',
            },
          ],
        },
      ],
    },
  },
  {
    // Tool configuration files run in Node.
    files: [
      'vite.config.ts',
      'vitest.config.ts',
      'vitest.integration.config.ts',
      'eslint.config.js',
    ],
    languageOptions: {
      globals: globals.node,
    },
  },
]);
