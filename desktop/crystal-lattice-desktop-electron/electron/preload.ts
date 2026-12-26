import { contextBridge, ipcRenderer } from 'electron';

import {
  BRIDGE_CALL_CHANNEL,
  BRIDGE_CHANGED_CHANNEL,
  OPEN_EXTERNAL_CHANNEL,
  REPLY_CHANNEL,
  REQUEST_CHANNEL,
} from './channels';

/**
 * The bridge the application offers, handed to the page when its window was
 * made: the bridge's address, this installation as the bridge knows it, and
 * where the provider returns to. Null where the application offers none.
 */
function readBridgeConfiguration(): unknown {
  const prefix = '--crystal-lattice-bridge=';
  const argument = process.argv.find((value) => value.startsWith(prefix));
  if (argument === undefined) {
    return null;
  }
  try {
    return JSON.parse(argument.slice(prefix.length));
  } catch {
    return null;
  }
}

/**
 * The only bridge between the renderer and the application. The renderer
 * cannot reach the network or the system by itself, and every operation here
 * is checked again in the application process before it does anything.
 *
 * Exposed operations, and nothing else:
 * - `send`: carries one request or cancel message to the application process;
 * - `onReply`: delivers the replies;
 * - `openExternalUrl`: opens a web link in the system browser;
 * - `bridgeCall`: asks for one thing of the bridge's account, by kind; the
 *   sign-in, the credentials, and the bridge's requests stay in the
 *   application process;
 * - `onBridgeChanged`: delivers the account's state when it changes there;
 * - `bridgeConfiguration`: the bridge the application offers, read once at
 *   start.
 */
contextBridge.exposeInMainWorld('crystalLattice', {
  send: (message: unknown) => {
    ipcRenderer.send(REQUEST_CHANNEL, message);
  },
  onReply: (handler: (reply: unknown) => void) => {
    ipcRenderer.on(REPLY_CHANNEL, (_event, reply) => handler(reply));
  },
  openExternalUrl: (url: unknown) => {
    return ipcRenderer.invoke(OPEN_EXTERNAL_CHANNEL, url);
  },
  bridgeCall: (kind: unknown, payload: unknown) => {
    return ipcRenderer.invoke(BRIDGE_CALL_CHANNEL, { kind, payload });
  },
  onBridgeChanged: (handler: (state: unknown) => void) => {
    const listener = (_event: unknown, state: unknown) => handler(state);
    ipcRenderer.on(BRIDGE_CHANGED_CHANNEL, listener);
    return () => {
      ipcRenderer.removeListener(BRIDGE_CHANGED_CHANNEL, listener);
    };
  },
  bridgeConfiguration: readBridgeConfiguration(),
});
