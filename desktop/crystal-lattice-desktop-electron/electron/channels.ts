/**
 * The names of the channels between the renderer's bridge and the application
 * process. Requests and cancels travel on one; replies come back on the other.
 * The bridge's account is asked on the third, and its changes come back on the fourth.
 */
export const REQUEST_CHANNEL = 'crystal-lattice:request';
export const REPLY_CHANNEL = 'crystal-lattice:reply';
export const OPEN_EXTERNAL_CHANNEL = 'crystal-lattice:open-external';
export const BRIDGE_CALL_CHANNEL = 'crystal-lattice:bridge-call';
export const BRIDGE_CHANGED_CHANNEL = 'crystal-lattice:bridge-changed';
