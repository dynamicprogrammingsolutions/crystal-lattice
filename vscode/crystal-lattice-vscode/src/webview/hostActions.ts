import type { FileReference } from '@crystal-lattice/frontend-web-ui';

import type { HostBridge } from './bridge';

/**
 * What the extension host does for the page. The page asks; VS Code acts.
 *
 * These are the mechanisms behind the actions of a link in a message. The
 * list of actions that shows them is in `markdown.tsx`.
 */
export interface HostActions {
  /** Opens a web address in the system browser. */
  openExternal(url: string): Promise<void>;
  /** Shows a web address in the browser VS Code has inside. */
  openInEditor(url: string): Promise<void>;
  /** Puts text on the clipboard of VS Code. */
  copy(text: string): Promise<void>;
  /**
   * Opens a file reference in an editor of VS Code, by default inside the
   * workspace. When nothing opens, the host says so with one of its own
   * notifications; the page shows none.
   */
  openFile(reference: FileReference): Promise<void>;
}

export function createHostActions(bridge: HostBridge): HostActions {
  return {
    async openExternal(url) {
      const reply = await bridge.callHost<{ opened: boolean }>('openExternal', { url });
      if (reply.opened !== true) {
        throw new Error(`VS Code did not open ${url}.`);
      }
    },
    async openInEditor(url) {
      await bridge.callHost('openInEditor', { url });
    },
    async copy(text) {
      await bridge.callHost('clipboard.write', { text });
    },
    async openFile(reference) {
      await bridge.callHost('reference.open', { ...reference });
    },
  };
}
