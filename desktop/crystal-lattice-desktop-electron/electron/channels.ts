/**
 * The names of the channels between the renderer's bridge and the application
 * process. Requests and cancels travel on one; replies come back on the other.
 */
export const REQUEST_CHANNEL = 'crystal-lattice:request';
export const REPLY_CHANNEL = 'crystal-lattice:reply';
export const OPEN_EXTERNAL_CHANNEL = 'crystal-lattice:open-external';
