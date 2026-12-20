import { expect, it } from 'vitest';

import { cn } from './cn';

it('a text role replaces another text size, whichever comes last', () => {
  expect(cn('text-sm', 'text-cl-small')).toBe('text-cl-small');
  expect(cn('text-cl-small', 'text-sm')).toBe('text-sm');
  expect(cn('text-cl-small', 'text-cl-tiny')).toBe('text-cl-tiny');
  expect(cn('text-[0.8rem]', 'text-cl-small')).toBe('text-cl-small');
});

it('a text role is a size, not a color: both stay', () => {
  expect(cn('text-(--cl-text)', 'text-cl-small')).toBe('text-(--cl-text) text-cl-small');
  expect(cn('text-cl-small', 'text-(--cl-danger)')).toBe('text-cl-small text-(--cl-danger)');
});

it('every role of the table is known to the merge', () => {
  for (const role of ['tiny', 'normal', 'message', 'code', 'markdown-body', 'markdown-h6']) {
    expect(cn('text-sm', `text-cl-${role}`), role).toBe(`text-cl-${role}`);
  }
});

it('merges the rest as before, with the shapes of value the components use', () => {
  expect(cn('p-2', 'p-4')).toBe('p-4');
  // An object gives classes by condition, as the components do; a later display wins.
  expect(cn('flex', { hidden: true, 'min-h-0': true }, ['flex-col'])).toBe(
    'hidden min-h-0 flex-col',
  );
  // What is not there is not a class.
  expect(cn('text-sm', undefined, null)).toBe('text-sm');
});
