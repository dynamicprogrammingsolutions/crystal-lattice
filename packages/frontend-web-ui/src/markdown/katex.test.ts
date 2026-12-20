import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, it } from 'vitest';

const directory = resolve(process.cwd(), 'src/markdown');
const stylesheet = readFileSync(resolve(directory, 'katex.css'), 'utf8');

it('ships every font of KaTeX once, in the one format the page needs', () => {
  const faces = stylesheet.match(/@font-face\s*\{[^}]*\}/g) ?? [];
  expect(faces).toHaveLength(20);
  const names = faces.map((face) => /url\(\.\/fonts\/([^)]+)\)/.exec(face)?.[1]);
  for (const name of names) {
    expect(name, 'a font of KaTeX').toMatch(/\.woff2$/);
    expect(existsSync(resolve(directory, 'fonts', name!)), name!).toBe(true);
  }
  expect(stylesheet).not.toMatch(/format\("(woff|truetype)"\)/);
  expect(readdirSync(resolve(directory, 'fonts')).sort()).toEqual(names.sort());
});

it('carries the rules that lay out math', () => {
  expect(stylesheet).toContain('.katex{');
  expect(stylesheet).toContain('.katex-display');
});
