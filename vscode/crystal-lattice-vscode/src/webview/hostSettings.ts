import type { HostBridge, HostNotice } from './bridge';
import type { HostSettingsNotice } from '../hostSettings';
import { textBaseVariableName } from '@crystal-lattice/frontend-web-ui';

export type { HostSettingsNotice };

/** A root element that takes custom properties, as the page's `documentElement`. */
export interface SettingsTarget {
  style: { setProperty(name: string, value: string): void };
}

/**
 * Sets the two bases of the text sizes on the page's root. They are declared
 * there, so every text role is resolved again under the new sizes.
 */
export function applyHostSettings(target: SettingsTarget, notice: HostSettingsNotice): void {
  target.style.setProperty(textBaseVariableName('ui'), `${notice.uiFontSize}px`);
  target.style.setProperty(textBaseVariableName('content'), `${notice.editorFontSize}px`);
}

/**
 * Asks the extension host for the settings, as the page does when it starts,
 * and sets them. A message the host sends before the page listens is not
 * heard, so the first settings come this way.
 */
export async function requestHostSettings(
  bridge: HostBridge,
  target: SettingsTarget,
): Promise<void> {
  const settings = await bridge.callHost<Omit<HostSettingsNotice, 'kind'>>('settings.get', {});
  applyHostSettings(target, { kind: 'settings', ...settings });
}

/** Has the page follow the settings the extension host sends. Returns a function that stops it. */
export function followHostSettings(bridge: HostBridge, target: SettingsTarget): () => void {
  return bridge.onNotice((notice: HostNotice) => {
    if (notice.kind === 'settings') {
      applyHostSettings(target, notice);
    }
  });
}
