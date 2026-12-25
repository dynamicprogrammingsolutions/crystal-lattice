import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, createWebPlatformAdapters } from '@crystal-lattice/frontend-web-ui';

import { WebMarkdown } from './markdown';
import { isServedByOwnServer, ownServerAddress } from './selfConnection';
import { shellBuildFrom, bridgeUrlFor, connectionTypesFor } from './shellConfig';
import { takeSignInReturn } from './signInReturn';

import './styles.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('The page is missing its #root element.');
}

// The page's own address is its server's in two cases. In development, the
// dev server proxies the API to the server configured by
// CRYSTAL_LATTICE_DEV_API. With `crystal-lattice --web`, the server serves the
// page and marks it, and the page connects to that server by itself.
// Any other built bundle is served statically and keeps the shared default address.
const servedByOwnServer = isServedByOwnServer(window);
const defaultAddress =
  import.meta.env.DEV || servedByOwnServer ? ownServerAddress(window.location) : undefined;

// A development page reaches a server through the dev server's proxy, which
// goes where CRYSTAL_LATTICE_DEV_API points. When it cannot connect, the page
// says why and this says where to look.
const connectionHint = import.meta.env.DEV
  ? 'This development page reaches a server through the dev server’s proxy. Start it with CRYSTAL_LATTICE_DEV_API set to the address the server prints, or start the server with --cors-origins http://localhost:5173 and enter its address here.'
  : undefined;

// What this page connects through, and whether it came back from a sign-in.
const build = shellBuildFrom(import.meta.env);
const surface = { servedByOwnServer };
const bridgeUrl = bridgeUrlFor(build, surface);
const bridgeReturn = takeSignInReturn(window.location, window.history);

createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createWebPlatformAdapters({
        bridge: bridgeUrl ? { bridgeUrl } : undefined,
        connectionTypes: connectionTypesFor(build, surface),
      })}
      components={{ Markdown: WebMarkdown }}
      defaultAddress={defaultAddress}
      connectionHint={connectionHint}
      autoConnectAddress={servedByOwnServer ? defaultAddress : undefined}
      bridgeReturn={bridgeReturn}
    />
  </StrictMode>,
);
