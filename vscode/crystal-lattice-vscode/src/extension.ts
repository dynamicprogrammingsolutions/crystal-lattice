import * as vscode from 'vscode';

import { createExtensionBridgeService, type ExtensionBridgeService } from './bridgeAccount';
import { oneAtATime } from './oneAtATime';
import { attachWebviewHost } from './webviewHost';

/** The view in the side bar that holds the UI, and the type of the panel in the editor area. */
export const VIEW_ID = 'crystalLattice.chat';
/** The command that shows the view. */
export const OPEN_COMMAND_ID = 'crystalLattice.open';
/** The command that opens the UI in an editor tab, which can be moved into a window of its own. */
export const OPEN_IN_EDITOR_COMMAND_ID = 'crystalLattice.openInEditor';
/** The title of the tab in the editor area. */
export const EDITOR_TAB_TITLE = 'Crystal Lattice';

class CrystalLatticeViewProvider implements vscode.WebviewViewProvider {
  constructor(
    private readonly extensionUri: vscode.Uri,
    private readonly state: vscode.Memento,
    private readonly bridge: ExtensionBridgeService | undefined,
  ) {}

  resolveWebviewView(view: vscode.WebviewView): void {
    const host = attachWebviewHost({
      webview: view.webview,
      extensionUri: this.extensionUri,
      state: this.state,
      bridge: this.bridge,
    });
    view.onDidDispose(() => host.dispose());
  }
}

/**
 * The UI in a tab of the editor area. There is at most one: a second call
 * shows the tab that exists. It has a page of its own, which does not share
 * what the view holds; each loads the saved connections for itself.
 */
function openInEditorTab(
  context: Pick<vscode.ExtensionContext, 'extensionUri' | 'globalState'>,
  bridge: ExtensionBridgeService | undefined,
): vscode.WebviewPanel {
  const webviewDirectory = vscode.Uri.joinPath(context.extensionUri, 'dist', 'webview');
  const panel = vscode.window.createWebviewPanel(
    VIEW_ID,
    EDITOR_TAB_TITLE,
    // Beside the editor that is active, or in the first group when none is.
    vscode.ViewColumn.Beside,
    {
      enableScripts: true,
      localResourceRoots: [webviewDirectory],
      // As with the view, so that a conversation and a draft survive a hidden tab.
      retainContextWhenHidden: true,
    },
  );
  const host = attachWebviewHost({
    webview: panel.webview,
    extensionUri: context.extensionUri,
    state: context.globalState,
    bridge,
  });
  panel.onDidDispose(() => host.dispose());
  return panel;
}

/** The setting that names the bridge the extension offers. Empty: it offers none. */
export const BRIDGE_URL_SETTING = 'crystalLattice.bridgeUrl';

/** The bridge the extension offers: its setting, or its environment, for development and tests. */
function offeredBridgeUrl(): string | undefined {
  const setting = vscode.workspace.getConfiguration().get<string | undefined>(BRIDGE_URL_SETTING);
  const url = process.env.CRYSTAL_LATTICE_BRIDGE_URL || setting;
  return typeof url === 'string' && url.trim() !== '' ? url.trim() : undefined;
}

/** What the extension gives its tests: the receiver of the sign-in's return, as the editor reaches it. */
export interface CrystalLatticeExtensionApi {
  bridge?: {
    /** The address the provider returns to. */
    readonly returnAddress: string;
    /** One return, as the editor's URI handler was given it. */
    handleUri(address: string): boolean;
  };
}

export async function activate(
  context: vscode.ExtensionContext,
): Promise<CrystalLatticeExtensionApi> {
  let bridge: ExtensionBridgeService | undefined;
  const bridgeUrl = offeredBridgeUrl();
  if (bridgeUrl !== undefined) {
    // The account of the bridge lives here: the sign-in core, the credentials
    // in the extension's secret storage, and the bridge's transport.
    bridge = await createExtensionBridgeService({
      bridgeUrl,
      secrets: context.secrets,
      state: context.globalState,
      openExternal: async (url) => {
        await vscode.env.openExternal(vscode.Uri.parse(url));
      },
      uriScheme: vscode.env.uriScheme,
      extensionId: context.extension.id,
    });
    // The provider returns to the extension's own address, and the editor
    // hands that address to this handler.
    const account = bridge;
    context.subscriptions.push(
      vscode.window.registerUriHandler({
        handleUri: (uri) => {
          account.handleUri(uri.toString(true));
        },
      }),
    );
  }

  const provider = new CrystalLatticeViewProvider(
    context.extensionUri,
    context.globalState,
    bridge,
  );
  const editorTab = oneAtATime(() => openInEditorTab(context, bridge));
  context.subscriptions.push(
    vscode.commands.registerCommand(OPEN_IN_EDITOR_COMMAND_ID, () => {
      // Where it is, in front; a column given here would move the tab.
      editorTab().reveal();
    }),
    // The view keeps its page while it is hidden, so an open conversation and
    // a draft survive. VS Code documents a memory cost for that.
    vscode.window.registerWebviewViewProvider(VIEW_ID, provider, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.commands.registerCommand(OPEN_COMMAND_ID, () =>
      vscode.commands.executeCommand(`${VIEW_ID}.focus`),
    ),
  );
  return bridge === undefined
    ? {}
    : {
        bridge: {
          returnAddress: bridge.configuration.returnAddress,
          handleUri: (address) => bridge?.handleUri(address),
        },
      };
}

export function deactivate(): void {
  // Nothing runs outside the lifetimes of the pages of the view and of the tab.
}
