import { SIGN_IN_RETURN_PATH } from '@crystal-lattice/frontend-web-ui';

/** The part of the page's address this reads. */
export interface PageAddress {
  readonly origin: string;
  readonly pathname: string;
  readonly search: string;
}

export interface PageHistory {
  readonly state: unknown;
  replaceState(state: unknown, unused: string, url: string): void;
}

/**
 * When the page is the return of a sign-in, the address the provider came
 * back to; otherwise undefined.
 *
 * The code and the state leave the address bar at once: they are replaced by
 * the page's plain address, so that a reload does not offer the same return
 * twice and the history does not keep them.
 */
export function takeSignInReturn(address: PageAddress, history: PageHistory): string | undefined {
  if (address.pathname !== SIGN_IN_RETURN_PATH) {
    return undefined;
  }
  const returned = `${address.origin}${address.pathname}${address.search}`;
  history.replaceState(history.state, '', `${address.origin}/`);
  return returned;
}
