/**
 * The settings of VS Code that the page follows. The extension host reads
 * them and sends them to the page: the workbench's font size does not reach
 * a webview as a variable, so the page cannot read it by itself.
 */

/** A message from the extension host that tells the page something, and needs no answer. */
export const SETTINGS_NOTICE_KIND = 'settings';

export interface HostSettingsNotice {
  kind: typeof SETTINGS_NOTICE_KIND;
  /** The font size of the text around the content: `window.fontSize`, in CSS pixels. */
  uiFontSize: number;
  /** The font size of message and Markdown text: `editor.fontSize`, in CSS pixels. */
  editorFontSize: number;
}

/** Reads one configuration value, as `getConfiguration(section).get(key, fallback)`. */
export type ConfigurationReader = <T>(section: string, key: string, fallback: T) => T;

interface FontSetting {
  readonly section: string;
  readonly key: string;
  /** VS Code's own default. */
  readonly fallback: number;
  readonly noticeField: 'uiFontSize' | 'editorFontSize';
}

const FONT_SETTINGS: readonly FontSetting[] = [
  { section: 'window', key: 'fontSize', fallback: 13, noticeField: 'uiFontSize' },
  { section: 'editor', key: 'fontSize', fallback: 14, noticeField: 'editorFontSize' },
];

/** A configuration key such as `window.fontSize`, for `affectsConfiguration`. */
export function configurationKey(setting: { section: string; key: string }): string {
  return `${setting.section}.${setting.key}`;
}

/** The configuration keys of the two font sizes. */
export function fontSettingKeys(): string[] {
  return FONT_SETTINGS.map(configurationKey);
}

/** True for a configuration change that moves the text. */
export function changesFontSettings(event: {
  affectsConfiguration(key: string): boolean;
}): boolean {
  return fontSettingKeys().some((key) => event.affectsConfiguration(key));
}

/** The notice with the two font sizes. A size that is missing or unusable takes VS Code's default. */
export function readHostSettings(read: ConfigurationReader): HostSettingsNotice {
  const notice: HostSettingsNotice = {
    kind: SETTINGS_NOTICE_KIND,
    uiFontSize: 13,
    editorFontSize: 14,
  };
  for (const setting of FONT_SETTINGS) {
    const value = read<number | undefined>(setting.section, setting.key, undefined);
    notice[setting.noticeField] =
      typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : setting.fallback;
  }
  return notice;
}
