import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, NarrowLayout } from '@crystal-lattice/frontend-web-ui';

import { createVsCodePlatformAdapters } from './adapters';

import './styles.css';

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('The page is missing its #root element.');
}

// The shared colors follow the VS Code theme wherever the theme's variables
// reach the page. Where they do not, the shared default theme stays.
const themeColor = getComputedStyle(document.documentElement).getPropertyValue(
  '--vscode-editor-background',
);
document.documentElement.classList.toggle('crystal-lattice-vscode-theme', themeColor.trim() !== '');

// The shared UI, with the adapters of this extension and the layout made for
// a narrow view. The shared default server address applies.
createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp adapters={createVsCodePlatformAdapters()} layout={NarrowLayout} />
  </StrictMode>,
);
