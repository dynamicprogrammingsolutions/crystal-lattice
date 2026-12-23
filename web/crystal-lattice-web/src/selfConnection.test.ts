import { describe, expect, it } from 'vitest';

import { isServedByOwnServer, ownServerAddress } from './selfConnection';

describe('isServedByOwnServer', () => {
  it('is true when the server marked the page', () => {
    expect(isServedByOwnServer({ __CRYSTAL_LATTICE_SERVED_BY_SERVER__: true })).toBe(true);
  });

  it('is false for a page that anything else serves', () => {
    expect(isServedByOwnServer({})).toBe(false);
    expect(isServedByOwnServer({ __CRYSTAL_LATTICE_SERVED_BY_SERVER__: false })).toBe(false);
    expect(isServedByOwnServer({ __CRYSTAL_LATTICE_SERVED_BY_SERVER__: 'true' as never })).toBe(
      false,
    );
  });
});

describe('ownServerAddress', () => {
  it('takes the host and the port of the page', () => {
    expect(ownServerAddress({ hostname: '127.0.0.1', port: '8080', protocol: 'http:' })).toEqual({
      host: '127.0.0.1',
      port: '8080',
    });
  });

  it('uses the default port of the scheme when the address shows none', () => {
    expect(ownServerAddress({ hostname: 'desktop.lan', port: '', protocol: 'http:' })).toEqual({
      host: 'desktop.lan',
      port: '80',
    });
    expect(ownServerAddress({ hostname: 'app.example', port: '', protocol: 'https:' })).toEqual({
      host: 'app.example',
      port: '443',
    });
  });

  it('falls back to localhost when the page has no host name', () => {
    expect(ownServerAddress({ hostname: '', port: '8080', protocol: 'http:' })).toEqual({
      host: 'localhost',
      port: '8080',
    });
  });
});
