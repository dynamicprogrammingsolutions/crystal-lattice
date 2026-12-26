import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { CrystalLatticeApp, NarrowLayout } from '@crystal-lattice/frontend-web-ui';

import { createVsCodePlatformAdapters } from './adapters';
import { createWebviewHostBridge, readBridgeConfiguration } from './bridge';
import { createHostActions } from './hostActions';
import { followHostSettings, requestHostSettings } from './hostSettings';
import { createVsCodeMarkdown } from './markdown';

import '@vscode/codicons/dist/codicon.css';
import './styles.css';

/** Written by the extension host into the page when it found the workspace's server. */
declare global {
  interface Window {
    __CRYSTAL_LATTICE_WORKSPACE_SERVER__?: { host: string; port: number };
    /** Written by the extension host into the page when the extension offers a bridge. */
    __CRYSTAL_LATTICE_BRIDGE__?: unknown;
  }
}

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

// The server that runs for the workspace, when the extension host found one.
// The page starts from it and connects to it by itself; without it, the
// shared default address applies and the user connects.
const found = window.__CRYSTAL_LATTICE_WORKSPACE_SERVER__;
// The form's kind of address: the port is text there.
const workspaceAddress =
  found === undefined ? undefined : { host: found.host, port: String(found.port) };

// The bridge the extension offers, when it offers one: the account lives in
// the extension host, and the page reads it.
const bridgeConfiguration = readBridgeConfiguration(window.__CRYSTAL_LATTICE_BRIDGE__);

// The shared UI, with what it needs from VS Code, and the components this
// shell replaces: the layout made for a narrow view, and the Markdown of a
// message composed with what VS Code can do with a link.
createRoot(rootElement).render(
  <StrictMode>
    <CrystalLatticeApp
      adapters={createVsCodePlatformAdapters({ bridge, bridgeConfiguration })}
      defaultAddress={workspaceAddress}
      autoConnectAddress={workspaceAddress}
      components={{
        Layout: NarrowLayout,
        Markdown: createVsCodeMarkdown(createHostActions(bridge)),
      }}
    />
  </StrictMode>,
);
