import { useCallback, useEffect, useRef, useState } from 'react';

import {
  api,
  type AppSettings,
  type BridgeOverview,
  type CliInfo,
  type CliInstallSource,
  type InstallRequest,
  type ReinstallRequest,
  type SetupOffer,
  type Workspace,
  type WorkspaceAction,
} from './api';
import { AddWorkspaceDialog } from './components/AddWorkspaceDialog';
import { BridgeDialog } from './components/BridgeDialog';
import { BridgeLine } from './components/BridgeLine';
import { ConnectPanel } from './components/ConnectPanel';
import { FirstRun } from './components/FirstRun';
import { LogView } from './components/LogView';
import { SettingsView } from './components/SettingsView';
import { SignIn, type SignInResult } from './components/SignIn';
import { WorkspaceTable } from './components/WorkspaceTable';

interface Notice {
  kind: 'error' | 'info';
  text: string;
}

/**
 * The window: the first run, the workspaces with their state and actions,
 * the settings, the lines about the command-line tool and the bridge, the
 * add-workspace dialog, a workspace's log, and its ways to connect.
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
  // The workspace whose ways to connect are shown.
  const [connectFor, setConnectFor] = useState<string | null>(null);
  // The bridge of this computer; read when needed, not at every refresh:
  // asking costs two commands.
  const [bridge, setBridge] = useState<BridgeOverview | null>(null);
  const [bridgeDialog, setBridgeDialog] = useState(false);
  // undefined: no sign-in; null: for the computer; a name: for that workspace.
  const [signInFor, setSignInFor] = useState<string | null | undefined>(undefined);
  // The tool whose bridge was read, so that it is read once per tool.
  const bridgeReadFor = useRef<string | null>(null);
  // Changes whenever the application listed the workspaces again, so views
  // that follow a workspace know to read again.
  const [revision, setRevision] = useState(0);

  /** Reads the bridge of this computer: whether an address is set, and the sign-in. */
  const loadBridge = useCallback(async () => {
    try {
      setBridge(await api.bridgeOverview());
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  }, []);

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
      // The line about the bridge is read once the tool is there, and again
      // only after something about the bridge changed: asking costs two
      // commands, too many for every refresh.
      if (info.found && bridgeReadFor.current !== info.path) {
        bridgeReadFor.current = info.path;
        void loadBridge();
      }
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    }
  }, [loadBridge]);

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
      api.onShowConnect((name) => {
        setLogFor(null);
        setConnectFor(name);
      }),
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

  const toolFound = tool?.found ?? false;

  /**
   * Changes how a workspace can be reached. The server restarts, so the user
   * is asked first; `what` completes the sentence that says what changes.
   */
  const changeReach = async (name: string, request: ReinstallRequest, what: string) => {
    let confirmed: boolean;
    try {
      confirmed = await api.confirm(
        `Restart ${name}?`,
        `${what}. The server restarts; its sessions are kept.`,
        'Restart',
      );
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
      return;
    }
    if (!confirmed) {
      return;
    }
    setNotice(null);
    setBusy(`${name}:reinstall`);
    try {
      const result = await api.reinstallWorkspace(name, request);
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

  const openBridgeDialog = () => setBridgeDialog(true);

  const bridgeSaved = (next: BridgeOverview) => {
    setBridge(next);
  };

  const signInFinished = (result: SignInResult) => {
    setSignInFor(undefined);
    if (result === 'authenticated') {
      setNotice({ kind: 'info', text: 'Signed in to the bridge.' });
    } else if (result === 'failed') {
      setNotice({ kind: 'error', text: 'The sign-in did not finish.' });
    }
    void loadBridge();
    void refresh();
  };

  const act = async (name: string, action: WorkspaceAction) => {
    setNotice(null);
    const key = `${name}:${action}`;
    setBusy(key);
    try {
      if (action === 'logs') {
        setConnectFor(null);
        setLogFor(name);
        return;
      }
      if (action === 'connect') {
        setLogFor(null);
        setConnectFor(name);
        return;
      }
      if (action === 'reinstall') {
        setBusy(null);
        await changeReach(
          name,
          {
            network: null,
            bonjour: null,
            bridge: null,
            bonjourServiceName: null,
            bridgeDisplayName: null,
            port: null,
          },
          `The service of ${name} is installed again from its definition, with the command-line tool in use`,
        );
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
    await copyText(address);
  };

  /** Puts an address on the clipboard and says so. */
  const copyText = async (address: string) => {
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

  const setDockIcon = async (enabled: boolean) => {
    try {
      await api.setDockIcon(enabled);
    } catch (reason) {
      setNotice({ kind: 'error', text: String(reason) });
    } finally {
      await refresh();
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
  const connecting =
    connectFor === null ? undefined : workspaces.find((w) => w.name === connectFor);
  const usingBridge = workspaces.filter((w) => w.reach.bridgeEnabled).length;
  const emptyRequest: ReinstallRequest = {
    network: null,
    bonjour: null,
    bridge: null,
    bonjourServiceName: null,
    bridgeDisplayName: null,
    port: null,
  };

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
        <BridgeLine
          overview={bridge}
          toolFound={toolFound}
          busy={busy !== null}
          onSetUp={openBridgeDialog}
          onChange={openBridgeDialog}
          onSignIn={() => setSignInFor(null)}
        />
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

      {signInFor !== undefined && <SignIn workspace={signInFor} onFinished={signInFinished} />}

      <main>
        {firstRun === true ? (
          <FirstRun
            tool={tool}
            offer={offer}
            workspaces={workspaces}
            installing={installing}
            settings={settings}
            bridge={bridge}
            busy={busy !== null}
            connectPanel={connectPanel}
            onInstall={installTool}
            onUseTool={() => setNotice(null)}
            onChooseTool={() => void chooseTool()}
            onPickFolder={() => void pickFolder()}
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
            bridge={bridge}
            onInstall={installTool}
            onChooseTool={() => void chooseTool()}
            onConnect={(name) => {
              setView('workspaces');
              setLogFor(null);
              setConnectFor(name);
            }}
            onOpenInstructions={() => void openInstructions()}
            onSignIn={(enabled) => void setSignIn(enabled)}
            onDockIcon={(enabled) => void setDockIcon(enabled)}
            onSetUpBridge={openBridgeDialog}
            onChangeBridge={openBridgeDialog}
            onSignInToBridge={() => setSignInFor(null)}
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
            {connecting !== undefined ? (
              connectPanel(connecting, () => setConnectFor(null))
            ) : logWorkspace === undefined ? (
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

      <BridgeDialog
        open={bridgeDialog}
        overview={bridge}
        usingBridge={usingBridge}
        onClose={() => setBridgeDialog(false)}
        onSaved={bridgeSaved}
        onSignIn={() => {
          setBridgeDialog(false);
          setSignInFor(null);
        }}
      />
      <AddWorkspaceDialog
        open={adding}
        initialFolder={initialFolder}
        workspaces={workspaces}
        installing={installing}
        bridgeConfigured={bridge?.configured ?? false}
        onSetUpBridge={openBridgeDialog}
        onInstall={install}
        onClose={() => setAdding(false)}
      />
    </div>
  );

  /** The ways to connect to one workspace, for the list and for the first run. */
  function connectPanel(workspace: Workspace, onBack: (() => void) | undefined) {
    if (workspace === undefined) {
      return null;
    }
    return (
      <ConnectPanel
        key={workspace.name}
        workspace={workspace}
        bridge={bridge}
        busy={busy !== null}
        onBack={onBack}
        onCopy={(text) => void copyText(text)}
        onAllowNetwork={() =>
          void changeReach(
            workspace.name,
            { ...emptyRequest, network: true },
            'Other devices on this network will be able to reach it',
          )
        }
        onAdvertise={() =>
          void changeReach(
            workspace.name,
            { ...emptyRequest, bonjour: true },
            'It will be advertised on this network',
          )
        }
        onUseBridge={() =>
          void changeReach(
            workspace.name,
            { ...emptyRequest, bridge: true },
            'It will register with the bridge',
          )
        }
        onSignIn={() => setSignInFor(bridge?.signIn === 'authenticated' ? workspace.folder : null)}
        onSetUpBridge={openBridgeDialog}
        onStart={() => void act(workspace.name, 'start')}
        onSaveNames={(request) =>
          void changeReach(
            workspace.name,
            request,
            'The names on the network and at the bridge change',
          )
        }
        onOpenInstructions={() => void openInstructions()}
      />
    );
  }
}
