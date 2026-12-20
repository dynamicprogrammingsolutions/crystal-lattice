import { expect, it } from 'vitest';

import { closeIncompleteMarkdown, normalizeDisplayMath } from './streaming';

it('closes a code fence that has no closing fence yet', () => {
  expect(closeIncompleteMarkdown('Here you go:\n```ts\nconst a = 1;')).toBe(
    'Here you go:\n```ts\nconst a = 1;\n```',
  );
  expect(closeIncompleteMarkdown('```')).toBe('```\n```');
});

it('closes a bold mark that has no partner yet', () => {
  expect(closeIncompleteMarkdown('It is **very')).toBe('It is **very**');
});

it('leaves what is complete as it is', () => {
  const complete = '# Title\n\n```ts\nconst a = 1;\n```\n\n**done**';
  expect(closeIncompleteMarkdown(complete)).toBe(complete);
  expect(closeIncompleteMarkdown('')).toBe('');
  expect(closeIncompleteMarkdown('Plain text, with an asterisk: 2 * 3')).toBe(
    'Plain text, with an asterisk: 2 * 3',
  );
});

it('puts display math written on one line into the form the parser treats as a block', () => {
  expect(normalizeDisplayMath('Text.\n\n$$a + b$$\n\nMore.')).toBe(
    'Text.\n\n$$\na + b\n$$\n\nMore.',
  );
  const untouched = 'Text.\n\n$$\na + b\n$$\n\n```sh\necho "$$kept$$"\n```\n\n`$$x$$` and $y$.';
  expect(normalizeDisplayMath(untouched)).toBe(untouched);
});

it('closes a bold mark where its paragraph ends, and one that spans lines', () => {
  expect(closeIncompleteMarkdown('**first\nsecond line')).toBe('**first\nsecond line**');
  // The paragraph ended with a blank line: its mark stays as written, and the code block is closed.
  expect(closeIncompleteMarkdown('A **mark.\n\n```ts\nconst a = 1;')).toBe(
    'A **mark.\n\n```ts\nconst a = 1;\n```',
  );
  // A mark inside a code block is not a mark.
  expect(closeIncompleteMarkdown('```\n**not bold')).toBe('```\n**not bold\n```');
});
