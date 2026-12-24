import { describe, expect, it } from 'vitest';

import {
  DEMO_BRIDGE_URL,
  LOCAL_BRIDGE_URL,
  bridgeUrlFor,
  connectionTypesFor,
  shellBuildFrom,
} from './shellConfig';

describe('what this build of the Web app connects through', () => {
  it('the page the command serves connects to its own server alone', () => {
    const surface = { servedByOwnServer: true };
    expect(
      bridgeUrlFor({ dev: false, bridgeUrl: 'https://bridge.example' }, surface),
    ).toBeUndefined();
    expect(bridgeUrlFor({ dev: true }, surface)).toBeUndefined();
    expect(connectionTypesFor({ dev: false }, surface)).toEqual(['direct']);
    expect(connectionTypesFor({ dev: true }, surface)).toEqual(['direct']);
  });

  it('the development page offers both, with the bridge of the local environment', () => {
    const surface = { servedByOwnServer: false };
    expect(bridgeUrlFor({ dev: true }, surface)).toBe(LOCAL_BRIDGE_URL);
    expect(LOCAL_BRIDGE_URL).toBe('http://localhost:4000');
    expect(connectionTypesFor({ dev: true }, surface)).toEqual(['direct', 'bridge']);
  });

  it('a built page served statically offers the bridge alone', () => {
    const surface = { servedByOwnServer: false };
    expect(bridgeUrlFor({ dev: false }, surface)).toBe(DEMO_BRIDGE_URL);
    expect(connectionTypesFor({ dev: false }, surface)).toEqual(['bridge']);
  });

  it('a bridge named at build time wins, whatever the page', () => {
    const surface = { servedByOwnServer: false };
    expect(
      bridgeUrlFor({ dev: false, bridgeUrl: 'https://bridge.crystallattice.dev/' }, surface),
    ).toBe('https://bridge.crystallattice.dev');
    expect(
      bridgeUrlFor({ dev: true, bridgeUrl: 'https://bridge.crystallattice.dev' }, surface),
    ).toBe('https://bridge.crystallattice.dev');
  });

  it('reads the build variables, ignoring a blank bridge', () => {
    expect(shellBuildFrom({ DEV: false, VITE_BRIDGE_URL: ' https://bridge.example ' })).toEqual({
      dev: false,
      bridgeUrl: 'https://bridge.example',
    });
    expect(shellBuildFrom({ DEV: true })).toEqual({ dev: true, bridgeUrl: undefined });
    expect(shellBuildFrom({ DEV: false, VITE_BRIDGE_URL: '   ' })).toEqual({
      dev: false,
      bridgeUrl: undefined,
    });
    // A blank named bridge is no bridge: the default stands.
    expect(
      bridgeUrlFor(shellBuildFrom({ DEV: false, VITE_BRIDGE_URL: '' }), {
        servedByOwnServer: false,
      }),
    ).toBe(DEMO_BRIDGE_URL);
  });
});
