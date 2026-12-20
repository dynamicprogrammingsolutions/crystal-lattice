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
