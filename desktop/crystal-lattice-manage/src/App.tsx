import { useCallback, useEffect, useState } from 'react';

import {
  api,
  type AppSettings,
  type CliInfo,
  type CliInstallSource,
  type InstallRequest,
  type SetupOffer,
  type Workspace,
  type WorkspaceAction,
} from './api';
import { AddWorkspaceDialog } from './components/AddWorkspaceDialog';
import { FirstRun } from './components/FirstRun';
import { LogView } from './components/LogView';
import { SettingsView } from './components/SettingsView';
import { WorkspaceTable } from './components/WorkspaceTable';

interface Notice {
  kind: 'error' | 'info';
  text: string;
}

/**
 * The window: the first run, the workspaces with their state and actions,
 * the settings, the line about the command-line tool, the add-workspace
 * dialog, and a workspace's log.
 */
export function App() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [tool, setTool] = useState<CliInfo | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [view, setView] = useState<'workspaces' | 'settings'>('workspaces');
  // Not known until the settings were read.
  const [firstRun, setFirstRun] = useState<boolean | null>(null);
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [offer, setOffer] = useState<SetupOffer | null>(null);
  const [adding, setAdding] = useState(false);
  const [initialFolder, setInitialFolder] = useState<string | undefined>(undefined);
  const [installing, setInstalling] = useState<{ folder: string; name: string } | null>(null);
  const [logFor, setLogFor] = useState<string | null>(null);
  // Changes whenever the application listed the workspaces again, so views
  // that follow a workspace know to read again.
  const [revision, setRevision] = useState(0);

  const refresh = useCallback(async () => {
    try {
      const [list, info, current, offered] = await Promise.all([
        api.listWorkspaces(),
        api.cliInfo(),
        api.settings(),
        api.setupOffer(),
      ]);
      setWorkspaces(list);
      setTool(info);
      setSettings(current);
      setOffer(offered);
      // The first run is shown once the settings say it was not done; what
      // the user decided in the window stands after that.
      setFirstRun((shown) => shown ?? !current.firstRunDone);
      setRevision((value) => value + 1);
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  }, []);

  useEffect(() => {
    // The state is set once the application has answered, not while the
    // effect runs; the rule cannot see that through `refresh`.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    const unlisteners: Array<() => void> = [];
    let disposed = false;
    void Promise.all([
      api.onWorkspacesChanged(() => void refresh()),
      api.onShowAdd(() => setAdding(true)),
      api.onShowLog((name) => setLogFor(name)),
      api.onNotice((text) => setNotice({ kind: 'error', text })),
      api.onShowSettings(() => setView('settings')),
      // The settings offer the tool; the first run, while it is shown, covers
      // it with its own step.
      api.onShowSetup(() => setView('settings')),
    ]).then((functions) => {
      if (disposed) {
        functions.forEach((unlisten) => unlisten());
      } else {
        unlisteners.push(...functions);
      }
    });
    return () => {
      disposed = true;
      unlisteners.forEach((unlisten) => unlisten());
    };
  }, [refresh]);

  const act = async (name: string, action: WorkspaceAction) => {
    setNotice(null);
    const key = `${name}:${action}`;
    setBusy(key);
    try {
      if (action === 'logs') {
        setLogFor(name);
        return;
      }
      if (action === 'remove') {
        const confirmed = await api.confirm(
          `Remove ${name}?`,
          `This stops the workspace's server and removes its service. The folder and everything in it, including its .crystal directory, stay as they are.`,
          'Remove',
        );
        if (!confirmed) {
          return;
        }
      }
      const result = await api.serviceAction(name, action);
      if (result.message !== '') {
        setNotice({ kind: result.ok ? 'info' : 'error', text: result.message });
      }
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    } finally {
      setBusy(null);
      await refresh();
    }
  };

  const copyAddress = async (name: string) => {
    const address = workspaces.find((workspace) => workspace.name === name)?.address;
    if (address === undefined || address === null) {
      setNotice({ kind: 'error', text: `${name} has no address to copy.` });
      return;
    }
    try {
      await api.copyText(address);
      setNotice({ kind: 'info', text: `${address} is on the clipboard.` });
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  };

  const onAction = (name: string, action: WorkspaceAction) => {
    if (action === 'copy_address') {
      void copyAddress(name);
    } else {
      void act(name, action);
    }
  };

  const install = async (request: InstallRequest) => {
    setNotice(null);
    setInstalling({ folder: request.folder, name: request.name ?? '' });
    try {
      const result = await api.installWorkspace(request);
      setNotice({ kind: result.ok ? 'info' : 'error', text: result.message });
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    } finally {
      setInstalling(null);
      setAdding(false);
      await refresh();
    }
  };

  /** Sets a workspace's log level; returns what the service command says about it. */
  const setLogLevel = async (name: string, level: string | null): Promise<string | undefined> => {
    try {
      const result = await api.setLogLevel(name, level);
      setNotice({ kind: result.ok ? 'info' : 'error', text: result.message });
      return result.message;
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
      return undefined;
    } finally {
      await refresh();
    }
  };

  const chooseTool = async () => {
    try {
      const info = await api.chooseCli();
      setTool(info);
      await refresh();
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  };

  /** Installs the command-line tool; the application says what happened. */
  const installTool = async (source: CliInstallSource) => {
    setNotice(null);
    try {
      const result = await api.installCli(source);
      setNotice({ kind: result.ok ? 'info' : 'error', text: result.message });
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    } finally {
      await refresh();
    }
  };

  const finishFirstRun = async () => {
    setFirstRun(false);
    try {
      await api.completeFirstRun();
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  };

  const setSignIn = async (enabled: boolean) => {
    try {
      await api.setStartAtSignIn(enabled);
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    } finally {
      await refresh();
    }
  };

  const openInstructions = async () => {
    try {
      await api.openMobileInstructions();
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  };

  /** Lets the user choose a folder, and opens the add-workspace dialog on it. */
  const pickFolder = async () => {
    try {
      const folder = await api.pickFolder();
      if (folder !== null) {
        setInitialFolder(folder);
        setAdding(true);
      }
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  };

  const logWorkspace = logFor === null ? undefined : workspaces.find((w) => w.name === logFor);

  return (
    <div className="app">
      <header className="topbar">
        <h1>Crystal Lattice Manage</h1>
        <p className="tool" data-testid="tool-line">
          {tool === null ? (
            'Looking for the Crystal Lattice command-line tool…'
          ) : tool.found ? (
            <>
              Command-line tool {tool.version ?? '(version unknown)'}:{' '}
              <span title={tool.path ?? undefined}>{tool.path}</span>
            </>
          ) : (
            (tool.problem ?? 'The Crystal Lattice command-line tool was not found.')
          )}
          {tool?.found ? (
            <button type="button" className="link" onClick={() => void chooseTool()}>
              Change…
            </button>
          ) : (
            // Without a tool, the settings offer to install or choose one.
            <button type="button" className="link" onClick={() => setView('settings')}>
              Set up…
            </button>
          )}
        </p>
        {firstRun !== true && view === 'workspaces' && (
          <button type="button" onClick={() => setView('settings')}>
            Settings
          </button>
        )}
      </header>

      {notice !== null && (
        <p
          className={`notice notice-${notice.kind}`}
          role={notice.kind === 'error' ? 'alert' : 'status'}
        >
          {notice.text}
          <button
            type="button"
            className="link"
            onClick={() => setNotice(null)}
            aria-label="Dismiss"
          >
            Dismiss
          </button>
        </p>
      )}

      <main>
        {firstRun === true ? (
          <FirstRun
            tool={tool}
            offer={offer}
            workspaces={workspaces}
            installing={installing}
            settings={settings}
            onInstall={installTool}
            onUseTool={() => setNotice(null)}
            onChooseTool={() => void chooseTool()}
            onPickFolder={() => void pickFolder()}
            onCopyAddress={copyAddress}
            onOpenInstructions={() => void openInstructions()}
            onSignIn={(enabled) => void setSignIn(enabled)}
            onFinish={() => void finishFirstRun()}
          />
        ) : view === 'settings' ? (
          <SettingsView
            tool={tool}
            offer={offer}
            workspaces={workspaces}
            settings={settings}
            onInstall={installTool}
            onChooseTool={() => void chooseTool()}
            onCopyAddress={copyAddress}
            onOpenInstructions={() => void openInstructions()}
            onSignIn={(enabled) => void setSignIn(enabled)}
            onRepeatFirstRun={() => setFirstRun(true)}
            onClose={() => setView('workspaces')}
          />
        ) : (
          <>
            <div className="toolbar">
              <button type="button" className="primary" onClick={() => setAdding(true)}>
                Add workspace…
              </button>
            </div>
            {logWorkspace === undefined ? (
              <WorkspaceTable workspaces={workspaces} busy={busy} onAction={onAction} />
            ) : (
              <LogView
                workspace={logWorkspace}
                revision={revision}
                onLogLevel={setLogLevel}
                onAction={onAction}
                onClose={() => setLogFor(null)}
              />
            )}
          </>
        )}
      </main>

      <AddWorkspaceDialog
        open={adding}
        initialFolder={initialFolder}
        workspaces={workspaces}
        installing={installing}
        onInstall={install}
        onClose={() => setAdding(false)}
      />
    </div>
  );
}
