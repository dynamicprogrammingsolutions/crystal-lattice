import * as vscode from 'vscode';
import { homedir } from 'node:os';
import { MessageRequestHandler } from '@crystal-lattice/frontend-sdk';

import type { ExtensionBridgeService } from './bridgeAccount';
import { openReference, type ReferenceHost } from './fileReference';
import { handleWebviewMessage } from './hostBridge';
import { changesFontSettings, readHostSettings } from './hostSettings';
import { createHostStore } from './hostStore';
import { createNonce, readWebviewAssets, renderWebviewPage } from './webviewHtml';
import { findWorkspaceServer } from './workspaceServer';

export interface WebviewHostOptions {
  /** The webview of a view or of a panel. Its options are set here. */
  webview: vscode.Webview;
  extensionUri: vscode.Uri;
  /** The extension's durable state, where saved connections live. */
  state: vscode.Memento;
  /** The account of a bridge in the extension host, when the extension offers a bridge. */
  bridge?: ExtensionBridgeService;
}

/** A page attached to the extension host. Call `dispose` when the webview goes away. */
export interface WebviewHost {
  dispose(): void;
  /** Sends the settings of the host to the page again. */
  postSettings(): void;
}

/** VS Code as the host of file references: the workspace is what opens, and the editor shows it. */
function referenceHost(): ReferenceHost {
  return {
    workspaceFolders: () =>
      vscode.workspace.workspaceFolders?.map((folder) => folder.uri.fsPath) ?? [],
    exists: async (absolutePath) => {
      try {
        const stat = await vscode.workspace.fs.stat(vscode.Uri.file(absolutePath));
        return (stat.type & vscode.FileType.Directory) === 0;
      } catch {
        return false;
      }
    },
    findByName: async (name) => {
      // A name is looked for in the files of the workspace, not in what the dependencies hold.
      const found = await vscode.workspace.findFiles(`**/${name}`, '**/node_modules/**', 50);
      return found.map((uri) => uri.fsPath);
    },
    open: async (absolutePath, line, column) => {
      const position =
        line === undefined
          ? undefined
          : new vscode.Position(line - 1, Math.max((column ?? 1) - 1, 0));
      await vscode.window.showTextDocument(vscode.Uri.file(absolutePath), {
        ...(position ? { selection: new vscode.Range(position, position) } : {}),
        preview: true,
      });
    },
    choose: async (title, absolutePaths) => {
      const picked = await vscode.window.showQuickPick(
        absolutePaths.map((absolutePath) => ({
          label: vscode.workspace.asRelativePath(vscode.Uri.file(absolutePath)),
          absolutePath,
        })),
        { title, placeHolder: title },
      );
      return picked ? absolutePaths.indexOf(picked.absolutePath) : undefined;
    },
    homeDirectory: () => homedir(),
  };
}

const configurationReader = <T>(section: string, key: string, fallback: T): T =>
  vscode.workspace.getConfiguration(section).get<T>(key, fallback);

/**
 * Composes the page in a webview and answers its messages.
 *
 * The page is composed here, so that every reference is a webview URI. Every
 * message from the page is read here: the page reaches nothing by itself.
 * The settings that the page follows are given when the page asks for them,
 * as it does when it starts, and sent again when one of them changes.
 */
export function attachWebviewHost(options: WebviewHostOptions): WebviewHost {
  const { webview, extensionUri, state, bridge } = options;
  const webviewDirectory = vscode.Uri.joinPath(extensionUri, 'dist', 'webview');
  webview.options = {
    enableScripts: true,
    localResourceRoots: [webviewDirectory],
  };
  // This page's requests through the bridge, for as long as the page is here.
  const bridgePage = bridge?.openPage() ?? null;

  // Development only: the address of the server that serves the page in place
  // of the build, when one is set. The packaged page never has it.
  const devServer = process.env.CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER || undefined;
  const assets = devServer === undefined ? readWebviewAssets(webviewDirectory.fsPath) : null;
  void composePage();

  async function composePage(): Promise<void> {
    const workspaceServer = await findWorkspaceServer({
      folders: (vscode.workspace.workspaceFolders ?? []).map((folder) => folder.uri.fsPath),
    });
    webview.html = renderWebviewPage({
      workspaceServer: workspaceServer === null ? undefined : workspaceServer,
      bridge: bridge?.configuration,
      scriptUri:
        assets === null
          ? ''
          : webview.asWebviewUri(vscode.Uri.joinPath(webviewDirectory, assets.script)).toString(),
      styleUri:
        assets === null || assets.stylesheet === null
          ? null
          : webview
              .asWebviewUri(vscode.Uri.joinPath(webviewDirectory, assets.stylesheet))
              .toString(),
      cspSource: webview.cspSource,
      nonce: createNonce(),
      devServer,
    });
  }

  const requests = new MessageRequestHandler({
    // The bridge's requests take the transport that carries what they need.
    transports:
      bridge && bridgePage ? [{ baseUrl: bridge.httpBaseUrl, transport: bridgePage.requests }] : [],
  });
  const stopAccount = bridge?.onChanged((accountState) => {
    void webview.postMessage({ kind: 'bridge.changed', state: accountState });
  });
  const disposables = [
    webview.onDidReceiveMessage((message: unknown) => {
      void handleWebviewMessage(message, {
        requests,
        store: createHostStore(state),
        bridge,
        bridgePage: bridgePage ?? undefined,
        openExternal: async (url) => {
          await vscode.env.openExternal(vscode.Uri.parse(url));
        },
        readSettings: () => readHostSettings(configurationReader),
        openReference: async (reference) => {
          const outcome = await openReference(reference, referenceHost());
          // When nothing opened, VS Code says so in its own way.
          if (outcome === 'not-found') {
            void vscode.window.showWarningMessage(
              `Crystal Lattice: ${reference.path} was not found in the workspace.`,
            );
          } else if (outcome === 'outside-workspace') {
            void vscode.window.showInformationMessage(
              `Crystal Lattice: ${reference.path} is outside the workspace, so it was not opened.`,
            );
          }
          return outcome;
        },
        copyText: async (text) => {
          await vscode.env.clipboard.writeText(text);
        },
        // VS Code's own browser, for a page the user wants to keep beside the code.
        openInEditor: async (url) => {
          await vscode.commands.executeCommand('simpleBrowser.show', url);
        },
      }).then((reply) => (reply === null ? undefined : webview.postMessage(reply)));
    }),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (changesFontSettings(event)) {
        postSettings();
      }
    }),
  ];

  function postSettings(): void {
    void webview.postMessage(readHostSettings(configurationReader));
  }

  // The page asks for the settings when it starts, and is told again when one changes.
  return {
    postSettings,
    dispose: () => {
      requests.dispose();
      // The page is gone: its requests through the bridge end with it.
      bridgePage?.dispose();
      stopAccount?.();
      for (const disposable of disposables) {
        disposable.dispose();
      }
    },
  };
}
