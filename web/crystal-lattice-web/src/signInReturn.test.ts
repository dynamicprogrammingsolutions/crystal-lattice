import { describe, expect, it, vi } from 'vitest';

import { takeSignInReturn, type PageAddress } from './signInReturn';

function history() {
  const replaceState = vi.fn();
  return { state: { inner: 1 }, replaceState };
}

describe('the return of a sign-in', () => {
  it('is taken when the page loads on the return route, and the code leaves the address bar', () => {
    const page = history();
    const returned = takeSignInReturn(
      {
        origin: 'http://localhost:5173',
        pathname: '/sign-in/callback',
        search: '?code=the-code&state=state-1',
      },
      page,
    );
    expect(returned).toBe('http://localhost:5173/sign-in/callback?code=the-code&state=state-1');
    // Replaced, not pushed: the history does not keep the code, and a reload does not offer it again.
    expect(page.replaceState).toHaveBeenCalledTimes(1);
    expect(page.replaceState).toHaveBeenCalledWith(page.state, '', 'http://localhost:5173/');
  });

  it('leaves a fragment out of what is handed over', () => {
    const page = history();
    const address = {
      origin: 'https://app.test',
      pathname: '/sign-in/callback',
      search: '?code=a&state=s',
      hash: '#x',
    } as PageAddress & { hash: string };
    expect(takeSignInReturn(address, page)).toBe(
      'https://app.test/sign-in/callback?code=a&state=s',
    );
  });

  it('is nothing on any other page, which is left alone', () => {
    const page = history();
    for (const pathname of ['/', '/sessions', '/sign-in', '/sign-in/callback/more']) {
      expect(
        takeSignInReturn(
          { origin: 'http://localhost:5173', pathname, search: '?code=the-code&state=s' },
          page,
        ),
      ).toBeUndefined();
    }
    expect(page.replaceState).not.toHaveBeenCalled();
  });
});
