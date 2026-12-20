import { expect, it } from 'vitest';

import { oneAtATime } from '../../src/oneAtATime';

function resource(name: string) {
  const listeners: Array<() => void> = [];
  return {
    name,
    onDidDispose: (callback: () => void) => {
      listeners.push(callback);
    },
    dispose: () => {
      for (const listener of listeners) {
        listener();
      }
    },
  };
}

it('keeps one tab: a second request shows the one that exists', () => {
  const opened: string[] = [];
  const tab = oneAtATime(() => {
    const created = resource(`tab-${opened.length + 1}`);
    opened.push(created.name);
    return created;
  });

  const first = tab();
  expect(tab()).toBe(first);
  expect(opened).toEqual(['tab-1']);
});

it('opens a tab again once the one that existed is gone', () => {
  const tab = oneAtATime(() => resource('tab'));
  const first = tab();
  first.dispose();
  const second = tab();
  expect(second).not.toBe(first);

  // A late notice that the first one is gone does not take the second with it.
  first.dispose();
  expect(tab()).toBe(second);
});
