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
 * The route alone is no return: a person who opens it by hand brought
 * nothing back. Only a query counts, the code and the state, or a refusal.
 *
 * They leave the address bar at once: they are replaced by the page's plain
 * address, so that a reload does not offer the same return twice and the
 * history does not keep them.
 */
export function takeSignInReturn(address: PageAddress, history: PageHistory): string | undefined {
  // A bare `?` is a query with nothing in it: a browser keeps that character.
  if (address.pathname !== SIGN_IN_RETURN_PATH || address.search.length <= 1) {
    return undefined;
  }
  const returned = `${address.origin}${address.pathname}${address.search}`;
  history.replaceState(history.state, '', `${address.origin}/`);
  return returned;
}
