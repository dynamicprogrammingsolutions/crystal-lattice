import js from '@eslint/js';
import { defineConfig, globalIgnores } from 'eslint/config';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default defineConfig([
  globalIgnores(['dist', 'release', 'node_modules', '.vscode-test']),
  {
    // The page: the shared UI and the adapters that reach the extension host.
    files: ['src/webview/**/*.{ts,tsx}'],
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
    // The extension host: the page's composition and the bridge behind it.
    files: ['src/*.ts'],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.node,
    },
  },
  {
    // Tests drive the bridge, the page composition, and the real VS Code from Node.
    files: ['test/**/*.ts', 'src/**/*.test.ts', 'src/**/*.test.tsx'],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    languageOptions: {
      ecmaVersion: 2022,
      globals: { ...globals.node, ...globals.browser },
    },
  },
  {
    // Tool configuration files run in Node.
    files: ['*.config.ts', '*.config.mjs'],
    languageOptions: {
      globals: globals.node,
    },
  },
]);
