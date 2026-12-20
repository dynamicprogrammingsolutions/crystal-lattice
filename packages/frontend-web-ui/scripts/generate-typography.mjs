// Writes `src/styles/typography.css` from the table in `src/theme/typography.ts`.
//
// The table is TypeScript and imports nothing, so it is transpiled on the
// spot and loaded from a data URL; no bundler and no extra dependency.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import ts from 'typescript';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const tablePath = resolve(packageRoot, 'src/theme/typography.ts');
const targetPath = resolve(packageRoot, 'src/styles/typography.css');

const { outputText } = ts.transpileModule(readFileSync(tablePath, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
});
const table = await import(
  `data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`
);

writeFileSync(targetPath, table.renderTypographyCss());
console.log(`Wrote ${targetPath}`);
