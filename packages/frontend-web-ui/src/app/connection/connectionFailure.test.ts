import { describe, expect, it, vi } from 'vitest';

import {
  describeDirectConnectionFailure,
  pageFromLocation,
  probeReachability,
} from './connectionFailure';

const loopbackPage = { origin: 'http://localhost:5173', secure: false };
const publicPage = { origin: 'https://app.crystallattice.dev', secure: true };
const address = { host: '127.0.0.1', port: 57743 };
const answers: (yes: boolean) => () => Promise<void> = (yes) =>
  yes
    ? async () => undefined
    : async () => {
        throw new TypeError('Failed to fetch');
      };
const refused = new TypeError('Failed to fetch');

describe('why a direct connection failed', () => {
  it('keeps the words of the limit and of a failure that has its own', async () => {
    expect(
      await describeDirectConnectionFailure(
        new Error('The server did not answer within 10 second(s).'),
        address,
        loopbackPage,
        answers(true),
      ),
    ).toBe('The server did not answer within 10 second(s).');
    expect(
      await describeDirectConnectionFailure(
        new Error('Connection refused'),
        address,
        loopbackPage,
        answers(true),
      ),
    ).toBe('Connection refused');
    expect(await describeDirectConnectionFailure({}, address, loopbackPage, answers(true))).toBe(
      'Could not connect to the server.',
    );
  });

  it('names an address that answers, but not as the server', async () => {
    const message = await describeDirectConnectionFailure(
      new Error('HTTP 502 GET /agents:'),
      address,
      loopbackPage,
      answers(true),
    );
    expect(message).toContain(
      "Something answered at 127.0.0.1:57743, but not as this app's server (HTTP 502)",
    );
    expect(message).toContain('the server prints its address when it starts');
  });

  it('a server that answered and admitted no page: the cause, the setting, and the page the server serves', async () => {
    const probe = vi.fn(answers(true));
    const message = await describeDirectConnectionFailure(refused, address, loopbackPage, probe);
    expect(probe).toHaveBeenCalledWith('http://127.0.0.1:57743/');
    expect(message).toBe(
      'The server at 127.0.0.1:57743 answered, but not to this page: it admits no pages from http://localhost:5173. Start the server with `--cors-origins http://localhost:5173`, or open the page it serves itself with `--web`.',
    );
  });

  it('a page without an origin names none', async () => {
    const message = await describeDirectConnectionFailure(
      refused,
      address,
      { origin: 'null', secure: false },
      answers(true),
    );
    expect(message).toContain('it admits no pages from elsewhere');
    expect(message).toContain('`--cors-origins <the origin of this page>`');
  });

  it('nothing answers where nothing does', async () => {
    const message = await describeDirectConnectionFailure(
      refused,
      address,
      loopbackPage,
      answers(false),
    );
    expect(message).toBe(
      'No server answers at http://127.0.0.1:57743. Check the host and the port: the server prints its address when it starts.',
    );
  });

  it('a public page that reaches nothing on the local network also names the permission', async () => {
    const message = await describeDirectConnectionFailure(
      refused,
      address,
      publicPage,
      answers(false),
    );
    expect(message).toContain(
      'No server answers at http://127.0.0.1:57743, or the browser did not let this page reach the local network.',
    );
  });

  it('a public page cannot reach plain HTTP that is not on its own machine, and is told without asking', async () => {
    const probe = vi.fn(answers(true));
    const message = await describeDirectConnectionFailure(
      refused,
      { host: '192.168.1.20', port: 8000 },
      publicPage,
      probe,
    );
    expect(probe).not.toHaveBeenCalled();
    expect(message).toBe(
      'A page loaded over HTTPS cannot reach 192.168.1.20:8000 over plain HTTP. A server on your own machine can be reached that way; another one from the Electron or VS Code app, or through the bridge.',
    );
    // Its own machine it can: the question is asked.
    await describeDirectConnectionFailure(refused, address, publicPage, probe);
    expect(probe).toHaveBeenCalledWith('http://127.0.0.1:57743/');
  });

  it('the page, as the browser describes it', () => {
    expect(
      pageFromLocation({ origin: 'https://app.crystallattice.dev', protocol: 'https:' }),
    ).toEqual({
      origin: 'https://app.crystallattice.dev',
      secure: true,
    });
    expect(pageFromLocation({ origin: 'http://localhost:5173', protocol: 'http:' }).secure).toBe(
      false,
    );
  });

  it("the page's own question is one any server answers, and nothing else is asked of it", async () => {
    const fetch = vi.fn(async () => new Response(null, { status: 404 }));
    vi.stubGlobal('fetch', fetch);
    try {
      await probeReachability('http://127.0.0.1:57743/');
      expect(fetch).toHaveBeenCalledWith(
        'http://127.0.0.1:57743/',
        expect.objectContaining({ mode: 'no-cors', cache: 'no-store' }),
      );
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
