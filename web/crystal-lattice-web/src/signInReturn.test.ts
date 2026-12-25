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
        pathname: '/sign-in',
        search: '?code=the-code&state=state-1',
      },
      page,
    );
    expect(returned).toBe('http://localhost:5173/sign-in?code=the-code&state=state-1');
    // Replaced, not pushed: the history does not keep the code, and a reload does not offer it again.
    expect(page.replaceState).toHaveBeenCalledTimes(1);
    expect(page.replaceState).toHaveBeenCalledWith(page.state, '', 'http://localhost:5173/');
  });

  it('leaves a fragment out of what is handed over', () => {
    const page = history();
    const address = {
      origin: 'https://app.test',
      pathname: '/sign-in',
      search: '?code=a&state=s',
      hash: '#x',
    } as PageAddress & { hash: string };
    expect(takeSignInReturn(address, page)).toBe('https://app.test/sign-in?code=a&state=s');
  });

  it('is nothing on any other page, which is left alone', () => {
    const page = history();
    // The old route, two levels deep, is a page like any other now.
    for (const pathname of ['/', '/sessions', '/sign-inx', '/sign-in/callback']) {
      expect(
        takeSignInReturn(
          { origin: 'http://localhost:5173', pathname, search: '?code=the-code&state=s' },
          page,
        ),
      ).toBeUndefined();
    }
    expect(page.replaceState).not.toHaveBeenCalled();
  });

  it('is nothing when a person opens the route by hand, bringing nothing back', () => {
    const page = history();
    for (const search of ['', '?']) {
      expect(
        takeSignInReturn({ origin: 'http://localhost:5173', pathname: '/sign-in', search }, page),
      ).toBeUndefined();
    }
    expect(page.replaceState).not.toHaveBeenCalled();
  });

  it('is a return when the provider refuses, so that the refusal is shown', () => {
    const page = history();
    expect(
      takeSignInReturn(
        {
          origin: 'http://localhost:5173',
          pathname: '/sign-in',
          search: '?error=access_denied&state=s',
        },
        page,
      ),
    ).toBe('http://localhost:5173/sign-in?error=access_denied&state=s');
  });
});
