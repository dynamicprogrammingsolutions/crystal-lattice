import * as vscode from 'vscode';
import { MessageRequestHandler } from '@crystal-lattice/frontend-sdk';

import { handleWebviewMessage } from './hostBridge';
import { createHostStore } from './hostStore';
import { createNonce, readWebviewAssets, renderWebviewPage } from './webviewHtml';

/** The view in the side bar that holds the UI. */
export const VIEW_ID = 'crystalLattice.chat';
/** The command that shows the view. */
export const OPEN_COMMAND_ID = 'crystalLattice.open';

class CrystalLatticeViewProvider implements vscode.WebviewViewProvider {
  constructor(
    private readonly extensionUri: vscode.Uri,
    private readonly state: vscode.Memento,
  ) {}

  resolveWebviewView(view: vscode.WebviewView): void {
    const webviewDirectory = vscode.Uri.joinPath(this.extensionUri, 'dist', 'webview');
    view.webview.options = {
      enableScripts: true,
      localResourceRoots: [webviewDirectory],
    };

    // The page is composed here, so that every reference is a webview URI.
    const assets = readWebviewAssets(webviewDirectory.fsPath);
    view.webview.html = renderWebviewPage({
      scriptUri: view.webview
        .asWebviewUri(vscode.Uri.joinPath(webviewDirectory, assets.script))
        .toString(),
      styleUri:
        assets.stylesheet === null
          ? null
          : view.webview
              .asWebviewUri(vscode.Uri.joinPath(webviewDirectory, assets.stylesheet))
              .toString(),
      cspSource: view.webview.cspSource,
      nonce: createNonce(),
    });

    // Every message from the page is read here; the page reaches nothing by itself.
    const requests = new MessageRequestHandler();
    view.onDidDispose(() => requests.dispose());
    view.webview.onDidReceiveMessage((message: unknown) => {
      void handleWebviewMessage(message, {
        requests,
        store: createHostStore(this.state),
        openExternal: async (url) => {
          await vscode.env.openExternal(vscode.Uri.parse(url));
        },
      }).then((reply) => (reply === null ? undefined : view.webview.postMessage(reply)));
    });
  }
}

export function activate(context: vscode.ExtensionContext): void {
  const provider = new CrystalLatticeViewProvider(context.extensionUri, context.globalState);
  context.subscriptions.push(
    // The view keeps its page while it is hidden, so an open conversation and
    // a draft survive. VS Code documents a memory cost for that.
    vscode.window.registerWebviewViewProvider(VIEW_ID, provider, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.commands.registerCommand(OPEN_COMMAND_ID, () =>
      vscode.commands.executeCommand(`${VIEW_ID}.focus`),
    ),
  );
}

export function deactivate(): void {
  // Nothing runs outside the view's own lifetime.
}
