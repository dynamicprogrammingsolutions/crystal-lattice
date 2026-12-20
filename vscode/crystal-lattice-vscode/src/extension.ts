import * as vscode from 'vscode';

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
  ) {}

  resolveWebviewView(view: vscode.WebviewView): void {
    const host = attachWebviewHost({
      webview: view.webview,
      extensionUri: this.extensionUri,
      state: this.state,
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
  });
  panel.onDidDispose(() => host.dispose());
  return panel;
}

export function activate(context: vscode.ExtensionContext): void {
  const provider = new CrystalLatticeViewProvider(context.extensionUri, context.globalState);
  const editorTab = oneAtATime(() => openInEditorTab(context));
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
}

export function deactivate(): void {
  // Nothing runs outside the lifetimes of the pages of the view and of the tab.
}
