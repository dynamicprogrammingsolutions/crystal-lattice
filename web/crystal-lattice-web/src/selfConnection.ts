import type { ConnectionAddress } from '@crystal-lattice/frontend-web-ui';

declare global {
  interface Window {
    /** Set by the server when it serves this page, which it does with `--web`. */
    __CRYSTAL_LATTICE_SERVED_BY_SERVER__?: boolean;
  }
}

/** What a page knows about its own address. */
export interface PageAddress {
  hostname: string;
  port: string;
  protocol: string;
}

/** The global object of the page. The server marks it when it serves the page. */
export type PageScope = Pick<Window, '__CRYSTAL_LATTICE_SERVED_BY_SERVER__'>;

/**
 * True when the server that serves this page has marked it, which it does
 * when it is started with `--web`. Such a page connects to that server.
 */
export function isServedByOwnServer(scope: PageScope): boolean {
  return scope.__CRYSTAL_LATTICE_SERVED_BY_SERVER__ === true;
}

/** The address of the server that serves this page. */
export function ownServerAddress(location: PageAddress): ConnectionAddress {
  const port = location.port || (location.protocol === 'https:' ? '443' : '80');
  return { host: location.hostname || 'localhost', port };
}
