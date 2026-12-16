import { contextBridge, ipcRenderer } from 'electron';

import { OPEN_EXTERNAL_CHANNEL, REPLY_CHANNEL, REQUEST_CHANNEL } from './channels';

/**
 * The only bridge between the renderer and the application. The renderer
 * cannot reach the network or the system by itself, and every operation here
 * is checked again in the application process before it does anything.
 *
 * Exposed operations, and nothing else:
 * - `send`: carries one request or cancel message to the application process;
 * - `onReply`: delivers the replies;
 * - `openExternalUrl`: opens a web link in the system browser.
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
});
