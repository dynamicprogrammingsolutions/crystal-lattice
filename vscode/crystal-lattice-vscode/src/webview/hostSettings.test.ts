import { expect, it, vi } from 'vitest';

import type { HostBridge } from './bridge';
import { applyHostSettings, followHostSettings, requestHostSettings } from './hostSettings';

function target() {
  const values = new Map<string, string>();
  return {
    values,
    style: {
      setProperty: (name: string, value: string) => {
        values.set(name, value);
      },
    },
  };
}

it('sets the two bases on the root, for the text around the content and for the content', () => {
  const page = target();
  applyHostSettings(page, { kind: 'settings', uiFontSize: 16, editorFontSize: 18 });
  expect(Object.fromEntries(page.values)).toEqual({
    '--cl-font-size-ui-base': '16px',
    '--cl-font-size-content-base': '18px',
  });
});

it('follows the settings the host sends, for as long as it is asked to', () => {
  const page = target();
  let listener: ((notice: unknown) => void) | null = null;
  const stop = vi.fn();
  const bridge = {
    onNotice: (handler: (notice: never) => void) => {
      listener = handler as (notice: unknown) => void;
      return stop;
    },
  } as unknown as HostBridge;

  const stopFollowing = followHostSettings(bridge, page);
  listener!({ kind: 'settings', uiFontSize: 12, editorFontSize: 12 });
  listener!({ kind: 'settings', uiFontSize: 15, editorFontSize: 20 });
  listener!({ kind: 'something-else' });

  expect(Object.fromEntries(page.values)).toEqual({
    '--cl-font-size-ui-base': '15px',
    '--cl-font-size-content-base': '20px',
  });
  stopFollowing();
  expect(stop).toHaveBeenCalledTimes(1);
});

it('asks the host for the settings, as the page does when it starts, and sets what it answers', async () => {
  const page = target();
  const callHost = vi.fn(async () => ({ uiFontSize: 16, editorFontSize: 18 }));
  const bridge = { callHost } as unknown as HostBridge;

  await requestHostSettings(bridge, page);

  expect(callHost).toHaveBeenCalledWith('settings.get', {});
  expect(Object.fromEntries(page.values)).toEqual({
    '--cl-font-size-ui-base': '16px',
    '--cl-font-size-content-base': '18px',
  });
});
