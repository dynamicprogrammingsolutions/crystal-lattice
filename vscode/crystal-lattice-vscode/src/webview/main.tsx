import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, NarrowLayout } from '@crystal-lattice/frontend-web-ui';

import { createVsCodePlatformAdapters } from './adapters';
import { createWebviewHostBridge } from './bridge';
import { createHostActions } from './hostActions';
import { followHostSettings, requestHostSettings } from './hostSettings';
import { createVsCodeMarkdown } from './markdown';

import '@vscode/codicons/dist/codicon.css';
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

// The text follows the font sizes of VS Code. The extension host sends them,
// because the workbench's font size does not reach the page as a variable.
const bridge = createWebviewHostBridge();
void requestHostSettings(bridge, document.documentElement);
followHostSettings(bridge, document.documentElement);

// The shared UI, with what it needs from VS Code, and the components this
// shell replaces: the layout made for a narrow view, and the Markdown of a
// message composed with what VS Code can do with a link. The shared default
// server address applies.
createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createVsCodePlatformAdapters({ bridge })}
      components={{
        Layout: NarrowLayout,
        Markdown: createVsCodeMarkdown(createHostActions(bridge)),
      }}
    />
  </StrictMode>,
);
