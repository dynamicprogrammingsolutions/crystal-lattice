import { expect, it, vi } from 'vitest';

import { isInside, openReference, type ReferenceHost } from '../../src/fileReference';

function host(overrides: Partial<ReferenceHost> = {}) {
  const calls = {
    opened: [] as Array<[string, number | undefined, number | undefined]>,
  };
  const base: ReferenceHost = {
    workspaceFolders: () => ['/work/project'],
    exists: async (path) =>
      ['/work/project/README.md', '/work/project/src/app/main.ts'].includes(path),
    findByName: async () => [],
    open: async (path, line, column) => {
      calls.opened.push([path, line, column]);
    },
    choose: async () => undefined,
    homeDirectory: () => '/home/me',
    ...overrides,
  };
  return { host: base, calls };
}

const reference = (path: string, extra: Partial<{ line: number; column: number }> = {}) => ({
  path,
  byNameOnly: !/[\\/]/.test(path),
  ...extra,
});

it('opens a relative path against the folder of the workspace, with its position', async () => {
  const { host: h, calls } = host();
  expect(await openReference(reference('src/app/main.ts', { line: 42, column: 7 }), h)).toBe(
    'opened',
  );
  expect(calls.opened).toEqual([['/work/project/src/app/main.ts', 42, 7]]);
});

it('opens a path written with the other separators, and one under the home directory', async () => {
  const { host: h, calls } = host();
  expect(await openReference(reference('src\\app\\main.ts'), h)).toBe('opened');
  expect(calls.opened).toEqual([['/work/project/src/app/main.ts', undefined, undefined]]);

  const home = host({
    workspaceFolders: () => ['/home/me/project'],
    exists: async (path) => path === '/home/me/project/README.md',
  });
  expect(await openReference(reference('~/project/README.md'), home.host)).toBe('opened');
  expect(home.calls.opened).toEqual([['/home/me/project/README.md', undefined, undefined]]);
});

it('does not open a file outside the workspace, even when it exists', async () => {
  const { host: h, calls } = host({ exists: async () => true });
  expect(await openReference(reference('/etc/hosts'), h)).toBe('outside-workspace');
  expect(await openReference(reference('~/secrets.txt'), h)).toBe('outside-workspace');
  expect(await openReference(reference('C:\\Windows\\win.ini'), h)).toBe('outside-workspace');
  expect(calls.opened).toEqual([]);
});

it('finds a file by its name when the name is unique, asks when it is not, and says when there is none', async () => {
  const anywhere = async () => true;
  const unique = host({
    findByName: async () => ['/work/project/src/MessageBubble.tsx'],
    exists: anywhere,
  });
  expect(await openReference(reference('MessageBubble.tsx', { line: 3 }), unique.host)).toBe(
    'opened',
  );
  expect(unique.calls.opened).toEqual([['/work/project/src/MessageBubble.tsx', 3, undefined]]);

  const several = ['/work/project/a/Copy.ts', '/work/project/b/Copy.ts'];
  const asked = vi.fn(async () => 1);
  const many = host({ findByName: async () => several, choose: asked, exists: anywhere });
  expect(await openReference(reference('Copy.ts'), many.host)).toBe('opened');
  expect(asked).toHaveBeenCalledWith('Open which Copy.ts?', several);
  expect(many.calls.opened).toEqual([['/work/project/b/Copy.ts', undefined, undefined]]);

  const declined = host({ findByName: async () => several, exists: anywhere });
  expect(await openReference(reference('Copy.ts'), declined.host)).toBe('cancelled');
  expect(declined.calls.opened).toEqual([]);

  const none = host({ findByName: async () => [] });
  expect(await openReference(reference('Copy.ts'), none.host)).toBe('not-found');
});

it('tells the inside of a folder from a path that only starts like it', () => {
  expect(isInside('/work/project/src', ['/work/project'])).toBe(true);
  expect(isInside('/work/project', ['/work/project/'])).toBe(true);
  expect(isInside('/work/project-other/src', ['/work/project'])).toBe(false);
});
