import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, it } from 'vitest';

const stylesheet = readFileSync(resolve(process.cwd(), 'src/markdown/markdown.css'), 'utf8');

/** What the rules that begin with a selector say. */
const declarations = (selector: string): string =>
  [
    ...stylesheet.matchAll(
      new RegExp(`(^|\n)${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')} \\{[^}]*\\}`, 'g'),
    ),
  ]
    .map((match) => match[0])
    .join('\n');

it('gives lists their markers back, which the base stylesheet removes', () => {
  expect(declarations('.cl-markdown ul')).toContain('list-style: disc');
  expect(declarations('.cl-markdown ol')).toContain('list-style: decimal');
  expect(declarations('.cl-markdown ul ul')).toContain('list-style: circle');
  // A task list has a box for each item instead of a marker.
  expect(declarations('.cl-markdown li.task-list-item')).toContain('list-style: none');
});

it('lets the address of a link be selected with one press', () => {
  expect(declarations('.cl-link-url')).toContain('user-select: all');
});

const declarationsOf = (selector: string): string =>
  [
    ...stylesheet.matchAll(
      new RegExp(`(^|\n)${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')} \\{[^}]*\\}`, 'g'),
    ),
  ]
    .map((match) => match[0])
    .join('\n');

it('keeps a word whole in a table cell, while text elsewhere may break anywhere', () => {
  // Elsewhere, breaking anywhere keeps a long path from running off the page.
  expect(declarationsOf('.cl-markdown')).toContain('overflow-wrap: anywhere');
  // In a cell, a word is one unit: a column is never narrower than its longest
  // word. With breaking anywhere, the narrow columns were squeezed to a letter
  // a line, and words were cut.
  const cells = declarationsOf('.cl-markdown th,\n.cl-markdown td');
  // A cell may still break inside a long word when it must; what counts is
  // that a word is not a place to break when a column's least width is found.
  expect(cells).toContain('overflow-wrap: break-word');
});
