import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp } from '@crystal-lattice/frontend-web-ui';

import { createElectronPlatformAdapters } from './adapters';
import { DesktopMarkdown } from './markdown';

import './styles.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('The page is missing its #root element.');
}

// The shared UI, with the adapters of this application. The default layout
// suits a desktop window, and the shared default server address applies.
createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createElectronPlatformAdapters()}
      components={{ Markdown: DesktopMarkdown }}
    />
  </StrictMode>,
);
