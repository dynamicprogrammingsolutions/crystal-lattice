import type { ConnectionType } from '@crystal-lattice/frontend-web-ui';

/**
 * What this build of the Web app connects through.
 *
 * - The page the command serves (`crystal-lattice --web`) connects to the
 *   server that serves it, by itself, and knows of no bridge.
 * - The development page offers both: the direct connection to a server on
 *   the machine, and the bridge of the local sign-in environment.
 * - A built page that is served statically offers the bridge: the one named
 *   at build time with `VITE_BRIDGE_URL`, else the demonstration bridge.
 */

/** The bridge the demonstration deployment runs. */
export const DEMO_BRIDGE_URL = 'https://bridgedemo.crystallattice.dev';

/** The bridge of the local sign-in environment, on the machine itself. */
export const LOCAL_BRIDGE_URL = 'http://localhost:4000';

export interface ShellBuild {
  /** Whether this is the development page. */
  dev: boolean;
  /** The bridge named at build time, without trailing slashes. */
  bridgeUrl?: string;
}

export interface ShellSurface {
  /** Whether the page is served by the server it connects to. */
  servedByOwnServer: boolean;
}

/** The bridge this page connects through, when it connects through one. */
export function bridgeUrlFor(build: ShellBuild, surface: ShellSurface): string | undefined {
  if (surface.servedByOwnServer) {
    return undefined;
  }
  if (build.bridgeUrl) {
    const trimmed = build.bridgeUrl.replace(/\/+$/, '');
    return trimmed.length > 0 ? trimmed : undefined;
  }
  return build.dev ? LOCAL_BRIDGE_URL : DEMO_BRIDGE_URL;
}

/** The connection types this page offers. */
export function connectionTypesFor(
  build: ShellBuild,
  surface: ShellSurface,
): readonly ConnectionType[] {
  if (surface.servedByOwnServer) {
    return ['direct'];
  }
  return build.dev ? ['direct', 'bridge'] : ['bridge'];
}

export function shellBuildFrom(env: { DEV: boolean; VITE_BRIDGE_URL?: string }): ShellBuild {
  const bridgeUrl =
    typeof env.VITE_BRIDGE_URL === 'string' ? env.VITE_BRIDGE_URL.trim() : undefined;
  return { dev: env.DEV, bridgeUrl: bridgeUrl && bridgeUrl.length > 0 ? bridgeUrl : undefined };
}
