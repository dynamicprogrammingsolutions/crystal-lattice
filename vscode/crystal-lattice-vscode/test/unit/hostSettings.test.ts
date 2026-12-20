import { expect, it } from 'vitest';

import {
  changesFontSettings,
  configurationKey,
  fontSettingKeys,
  readHostSettings,
} from '../../src/hostSettings';

/** A configuration whose keys answer as VS Code's do: a missing value gives the fallback. */
function configuration(values: Record<string, unknown>) {
  return <T>(section: string, key: string, fallback: T): T => {
    const value = values[`${section}.${key}`];
    return (value === undefined ? fallback : value) as T;
  };
}

it('reads the two font sizes of VS Code', () => {
  const notice = readHostSettings(configuration({ 'window.fontSize': 16, 'editor.fontSize': 18 }));
  expect(notice).toEqual({ kind: 'settings', uiFontSize: 16, editorFontSize: 18 });
});

it('falls back to the defaults of VS Code for a size that is missing or unusable', () => {
  expect(readHostSettings(configuration({}))).toEqual({
    kind: 'settings',
    uiFontSize: 13,
    editorFontSize: 14,
  });
  expect(
    readHostSettings(configuration({ 'window.fontSize': 0, 'editor.fontSize': 'large' })),
  ).toEqual({ kind: 'settings', uiFontSize: 13, editorFontSize: 14 });
  expect(
    readHostSettings(configuration({ 'window.fontSize': Number.NaN, 'editor.fontSize': -2 })),
  ).toEqual({ kind: 'settings', uiFontSize: 13, editorFontSize: 14 });
});

it('knows the two settings, and whether a change concerns them', () => {
  expect(fontSettingKeys()).toEqual(['window.fontSize', 'editor.fontSize']);
  expect(configurationKey({ section: 'window', key: 'fontSize' })).toBe('window.fontSize');

  const changed = (keys: string[]) => ({
    affectsConfiguration: (key: string) => keys.includes(key),
  });
  expect(changesFontSettings(changed(['window.fontSize']))).toBe(true);
  expect(changesFontSettings(changed(['editor.fontSize']))).toBe(true);
  expect(changesFontSettings(changed(['editor.fontFamily', 'workbench.colorTheme']))).toBe(false);
});
