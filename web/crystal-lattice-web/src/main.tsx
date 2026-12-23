import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, createWebPlatformAdapters } from '@crystal-lattice/frontend-web-ui';

import { WebMarkdown } from './markdown';
import { isServedByOwnServer, ownServerAddress } from './selfConnection';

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

createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createWebPlatformAdapters()}
      components={{ Markdown: WebMarkdown }}
      defaultAddress={defaultAddress}
      autoConnectAddress={servedByOwnServer ? defaultAddress : undefined}
    />
  </StrictMode>,
);
