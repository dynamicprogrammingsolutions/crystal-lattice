import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, createWebPlatformAdapters } from '@crystal-lattice/frontend-web-ui';

import { WebMarkdown } from './markdown';

import './styles.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('The page is missing its #root element.');
}

// In development the dev server proxies the API to the server configured by
// CRYSTAL_LATTICE_DEV_API, so the page's own address is the one to connect to.
// A built bundle is served statically and keeps the shared default address.
const defaultAddress = import.meta.env.DEV
  ? { host: window.location.hostname || 'localhost', port: window.location.port || '8080' }
  : undefined;

createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createWebPlatformAdapters()}
      components={{ Markdown: WebMarkdown }}
      defaultAddress={defaultAddress}
    />
  </StrictMode>,
);
