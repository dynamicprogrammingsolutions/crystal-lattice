import { expect, it } from 'vitest';

import { isWebUrl, parseFileReference, referenceText, splitProseReferences } from './references';

const NAME = /^[\w.+-]+\.(?:ts|md|json)$/;

it.each([
  ['src/app/main.ts', { path: 'src/app/main.ts', byNameOnly: false }],
  ['./x.py', { path: './x.py', byNameOnly: false }],
  ['/abs/file.txt', { path: '/abs/file.txt', byNameOnly: false }],
  ['~/notes/a.md#L42', { path: '~/notes/a.md', line: 42, byNameOnly: false }],
  ['docs/a.md#L42C3', { path: 'docs/a.md', line: 42, column: 3, byNameOnly: false }],
  ['src/a.ts:42', { path: 'src/a.ts', line: 42, byNameOnly: false }],
  ['src/a.ts:42:7', { path: 'src/a.ts', line: 42, column: 7, byNameOnly: false }],
  ['C:\\src\\main.cs', { path: 'C:\\src\\main.cs', byNameOnly: false }],
  ['package.json', { path: 'package.json', byNameOnly: true }],
])('parses %j', (target, expected) => {
  expect(parseFileReference(target, NAME)).toEqual(expected);
});

it.each([
  '',
  ' ',
  'two words',
  'https://example.com/a.ts',
  '#',
  '#L42',
  'src/',
  'src/a.ts:0',
  'src/a.ts:1:0',
  // A name alone counts only when it matches the shell's pattern.
  'Makefile',
  'example.com',
])('is no reference: %j', (target) => {
  expect(parseFileReference(target, NAME)).toBeNull();
});

it('leaves a name alone to the shell, and writes a reference as it was', () => {
  expect(parseFileReference('Dockerfile', /^Dockerfile$/)).toEqual({
    path: 'Dockerfile',
    byNameOnly: true,
  });
  expect(referenceText({ path: 'a.ts', line: 4, column: 2, byNameOnly: true })).toBe('a.ts:4:2');
  expect(referenceText({ path: 'a.ts', byNameOnly: true })).toBe('a.ts');
});

it('tells a web link from anything else', () => {
  expect(isWebUrl('https://example.com')).toBe(true);
  expect(isWebUrl('mailto:a@example.com')).toBe(true);
  expect(isWebUrl('javascript:alert(1)')).toBe(false);
  expect(isWebUrl('src/a.ts')).toBe(false);
});

it('splits prose by a pattern, and leaves the rest as it was', () => {
  const pattern = /\b[\w/]+\.md:\d+/g;
  expect(splitProseReferences('See docs/a.md:2, not b.md, or c/d.md:4.', pattern)).toEqual([
    'See ',
    { text: 'docs/a.md:2' },
    ', not b.md, or ',
    { text: 'c/d.md:4' },
    '.',
  ]);
});
