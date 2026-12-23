import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { api, type CliInfo, type Workspace, type WorkspaceAction } from './api';
import { actionLabel, folderName, parsePort, slugify } from './words';

vi.mock('./api', () => ({
  LOG_LEVELS: ['DEBUG', 'INFO', 'WARNING', 'ERROR'],
  api: {
    listWorkspaces: vi.fn(),
    cliInfo: vi.fn(),
    installWorkspace: vi.fn(),
    serviceAction: vi.fn(),
    readLog: vi.fn(),
    revealLogFile: vi.fn(),
    copyText: vi.fn(),
    setLogLevel: vi.fn(),
    pickFolder: vi.fn(),
    confirm: vi.fn(),
    chooseCli: vi.fn(),
    onCliInstallProgress: vi.fn(),
    onWorkspacesChanged: vi.fn(),
    onShowAdd: vi.fn(),
    onShowLog: vi.fn(),
    onNotice: vi.fn(),
  },
}));

import { AddWorkspaceDialog } from './components/AddWorkspaceDialog';
import { BridgeLine } from './components/BridgeLine';
import { ConnectPanel } from './components/ConnectPanel';
import { LogView } from './components/LogView';
import { ToolSetup, progressText } from './components/ToolSetup';
import { WorkspaceTable } from './components/WorkspaceTable';

const mocked = vi.mocked(api);

function workspace(overrides: Partial<Workspace> = {}): Workspace {
  return {
    name: 'iocharts',
    folder: '/Users/me/Dev/iocharts',
    state: 'running',
    text: 'Running on http://127.0.0.1:8123',
    address: 'http://127.0.0.1:8123',
    actions: ['stop', 'restart', 'copy_address', 'logs'],
    logFile: '/Users/me/.crystal/services/iocharts/service.log',
    logLevel: null,
    applicationLogFile: '/Users/me/Dev/iocharts/.crystal/crystal.log',
    reach: {
      localUrl: 'http://127.0.0.1:8123',
      networkUrl: null,
      network: false,
      bonjour: false,
      bonjourName: null,
      bonjourRegistered: null,
      bridgeEnabled: false,
      bridgeUrl: null,
      bridgeName: null,
      bridgeState: null,
    },
    ...overrides,
  };
}

const unlisten = () => vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  mocked.onWorkspacesChanged.mockResolvedValue(unlisten());
  mocked.onShowAdd.mockResolvedValue(unlisten());
  mocked.onShowLog.mockResolvedValue(unlisten());
  mocked.onNotice.mockResolvedValue(unlisten());
});

describe('words', () => {
  it('turns a folder name into a service name', () => {
    expect(slugify('Iocharts')).toBe('iocharts');
    expect(slugify('My Project (2)')).toBe('my-project-2');
    expect(slugify('Árvíztűrő Tükörfúrógép')).toBe('arvizturo-tukorfurogep');
    expect(slugify('...data-viz...')).toBe('data-viz');
    expect(slugify('___')).toBeNull();
    expect(slugify('a'.repeat(80))).toHaveLength(64);
  });

  it('names the last part of a folder', () => {
    expect(folderName('/Users/me/Dev/iocharts')).toBe('iocharts');
    expect(folderName('C:\\Users\\me\\Dev\\iocharts\\')).toBe('iocharts');
    expect(folderName('')).toBe('');
  });

  it('reads a port or says what is wrong with it', () => {
    expect(parsePort('')).toBeNull();
    expect(parsePort(' 8123 ')).toBe(8123);
    expect(parsePort('abc')).toBe('A port is a number.');
    expect(parsePort('70000')).toBe('A port is between 1 and 65535.');
    expect(parsePort('0')).toBe('A port is between 1 and 65535.');
  });

  it('names the actions', () => {
    (['start', 'stop', 'restart', 'copy_address', 'logs', 'remove'] as WorkspaceAction[]).forEach(
      (action) => expect(actionLabel(action)).toMatch(/\S/),
    );
  });
});

describe('the workspaces table', () => {
  it('shows each workspace with its state text and only its actions', () => {
    render(
      <WorkspaceTable
        workspaces={[
          workspace(),
          workspace({
            name: 'demo',
            folder: '/Users/me/Dev/demo',
            state: 'stopped',
            text: 'Stopped',
            address: null,
            actions: ['start', 'restart', 'logs'],
          }),
        ]}
        busy={null}
        onAction={() => undefined}
      />,
    );
    expect(screen.getByText('iocharts')).toBeTruthy();
    expect(screen.getByText('/Users/me/Dev/iocharts')).toBeTruthy();
    expect(screen.getByText('Running on http://127.0.0.1:8123')).toBeTruthy();
    expect(screen.getByText('Stopped')).toBeTruthy();
    expect(screen.getByText('Copy address')).toBeTruthy();
    // Two rows of start/stop/restart/log buttons: one set per workspace.
    expect(screen.getAllByRole('button', { name: 'Stop' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: 'Start' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: 'Logs' })).toHaveLength(2);
    expect(screen.getAllByRole('button', { name: 'Remove…' })).toHaveLength(2);
  });

  it('passes a chosen action to the application with its workspace', () => {
    const onAction = vi.fn();
    render(<WorkspaceTable workspaces={[workspace()]} busy={null} onAction={onAction} />);
    fireEvent.click(screen.getByRole('button', { name: 'Restart' }));
    expect(onAction).toHaveBeenCalledWith('iocharts', 'restart');
  });

  it('shows a server that is preparing its plugins with the words of the service command', () => {
    render(
      <WorkspaceTable
        workspaces={[
          workspace({
            state: 'preparing_plugins',
            text: 'Installing plugin: /dev/tools (3 of 12)',
            address: null,
            actions: ['stop', 'restart', 'logs'],
          }),
        ]}
        busy={null}
        onAction={() => undefined}
      />,
    );
    expect(screen.getByText('Installing plugin: /dev/tools (3 of 12)')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Start' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Stop' })).toBeTruthy();
  });

  it('disables every button while an operation runs', () => {
    render(
      <WorkspaceTable workspaces={[workspace()]} busy="iocharts:stop" onAction={() => undefined} />,
    );
    screen
      .getAllByRole('button')
      .forEach((button) => expect((button as HTMLButtonElement).disabled).toBe(true));
  });
});

describe('the add-workspace dialog', () => {
  it('fills the name from the folder and installs with what was chosen', async () => {
    mocked.pickFolder.mockResolvedValue('/Users/me/Dev/iocharts');
    const onInstall = vi.fn().mockResolvedValue(undefined);
    render(
      <AddWorkspaceDialog
        bridgeConfigured={false}
        onSetUpBridge={() => undefined}
        open
        onInstall={onInstall}
        installing={null}
        onClose={() => undefined}
        workspaces={[]}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Choose folder' }));
    await waitFor(() =>
      expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('iocharts'),
    );
    fireEvent.change(screen.getByLabelText('Port'), { target: { value: '8123' } });
    fireEvent.click(screen.getByLabelText('Other devices on this network can reach it'));
    fireEvent.click(screen.getByRole('button', { name: 'Install and start' }));
    await waitFor(() =>
      expect(onInstall).toHaveBeenCalledWith({
        folder: '/Users/me/Dev/iocharts',
        name: 'iocharts',
        port: 8123,
        network: true,
        bonjour: false,
        bridge: false,
        bonjourServiceName: '',
        bridgeDisplayName: '',
      }),
    );
  });

  it('refuses a port that is not one and does not install', async () => {
    const onInstall = vi.fn();
    render(
      <AddWorkspaceDialog
        bridgeConfigured={false}
        onSetUpBridge={() => undefined}
        open
        onInstall={onInstall}
        installing={null}
        onClose={() => undefined}
        workspaces={[]}
      />,
    );
    fireEvent.change(screen.getByLabelText('Folder'), {
      target: { value: '/Users/me/Dev/iocharts' },
    });
    fireEvent.change(screen.getByLabelText('Port'), { target: { value: '70000' } });
    fireEvent.click(screen.getByRole('button', { name: 'Install and start' }));
    await screen.findByText('A port is between 1 and 65535.');
    expect(onInstall).not.toHaveBeenCalled();
  });

  it('refuses a folder that already has a service, in the words of the service', async () => {
    const onInstall = vi.fn();
    render(
      <AddWorkspaceDialog
        bridgeConfigured={false}
        onSetUpBridge={() => undefined}
        open
        onInstall={onInstall}
        installing={null}
        onClose={() => undefined}
        workspaces={[workspace()]}
      />,
    );
    fireEvent.change(screen.getByLabelText('Folder'), {
      target: { value: '/Users/me/Dev/iocharts' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Install and start' }));
    await screen.findByText('This folder already has a service: iocharts.');
    expect(onInstall).not.toHaveBeenCalled();
  });

  it('shows what the server does while it starts', () => {
    render(
      <AddWorkspaceDialog
        bridgeConfigured={false}
        onSetUpBridge={() => undefined}
        open
        onInstall={vi.fn()}
        onClose={() => undefined}
        workspaces={[workspace({ state: 'starting', text: 'Starting…', actions: [] })]}
        installing={{ folder: '/Users/me/Dev/iocharts', name: 'iocharts' }}
      />,
    );
    expect(screen.getByText('Starting…')).toBeTruthy();
  });
});

describe('the log view', () => {
  const onLogLevel = vi.fn().mockResolvedValue(undefined);

  it('reads the log of its workspace and can show the file', async () => {
    mocked.readLog.mockResolvedValue('[service iocharts] supervisor pid=1 starting');
    mocked.revealLogFile.mockResolvedValue(undefined);
    const onClose = vi.fn();
    render(
      <LogView
        workspace={workspace()}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={() => undefined}
        onClose={onClose}
      />,
    );
    await screen.findByText('[service iocharts] supervisor pid=1 starting');
    expect(mocked.readLog).toHaveBeenCalledWith('iocharts', 200, 'service');
    fireEvent.click(screen.getByRole('button', { name: 'Open log file' }));
    await waitFor(() => expect(mocked.revealLogFile).toHaveBeenCalledWith('iocharts', 'service'));
    fireEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onClose).toHaveBeenCalled();
  });

  it('reads the log again when the workspaces change', async () => {
    mocked.readLog.mockResolvedValue('first');
    function Follow() {
      const [revision, setRevision] = useState(0);
      return (
        <>
          <button onClick={() => setRevision((value) => value + 1)}>refresh</button>
          <LogView
            workspace={workspace()}
            revision={revision}
            onLogLevel={onLogLevel}
            onAction={() => undefined}
            onClose={() => undefined}
          />
        </>
      );
    }
    render(<Follow />);
    await screen.findByText('first');
    fireEvent.click(screen.getByRole('button', { name: 'refresh' }));
    await waitFor(() => expect(mocked.readLog).toHaveBeenCalledTimes(2));
  });

  it('offers the application log and reads it when chosen', async () => {
    mocked.readLog.mockImplementation(async (_name, _lines, source) =>
      source === 'application' ? 'the diagnosis' : 'the service log',
    );
    render(
      <LogView
        workspace={workspace()}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={() => undefined}
        onClose={() => undefined}
      />,
    );
    await screen.findByText('the service log');
    fireEvent.click(screen.getByRole('button', { name: 'Application log' }));
    await screen.findByText('the diagnosis');
    expect(mocked.readLog).toHaveBeenCalledWith('iocharts', 200, 'application');
    expect(
      screen.getByRole('button', { name: 'Application log' }).getAttribute('aria-pressed'),
    ).toBe('true');
  });

  it('does not offer an application log the workspace does not write', async () => {
    mocked.readLog.mockResolvedValue('service only');
    render(
      <LogView
        workspace={workspace({ applicationLogFile: null })}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={() => undefined}
        onClose={() => undefined}
      />,
    );
    await screen.findByText('service only');
    expect(
      (screen.getByRole('button', { name: 'Application log' }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it('sets the log level and shows what the service command says about it', async () => {
    const note =
      'applies when the server starts again: crystal-lattice service restart --name iocharts';
    onLogLevel.mockResolvedValueOnce(note);
    mocked.readLog.mockResolvedValue('log');
    render(
      <LogView
        workspace={workspace({ logLevel: 'INFO' })}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={() => undefined}
        onClose={() => undefined}
      />,
    );
    await screen.findByText('log');
    const select = screen.getByLabelText('Log level') as HTMLSelectElement;
    expect(select.value).toBe('INFO');
    fireEvent.change(select, { target: { value: 'DEBUG' } });
    await screen.findByText(note);
    expect(onLogLevel).toHaveBeenCalledWith('iocharts', 'DEBUG');
    expect(screen.getByText('Applies after a restart')).toBeTruthy();
  });

  it('restarts the workspace from the log view', async () => {
    const onAction = vi.fn();
    mocked.readLog.mockResolvedValue('log');
    render(
      <LogView
        workspace={workspace()}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={onAction}
        onClose={() => undefined}
      />,
    );
    await screen.findByText('log');
    fireEvent.click(screen.getByRole('button', { name: 'Restart' }));
    expect(onAction).toHaveBeenCalledWith('iocharts', 'restart');
  });

  it('shows why a log could not be read', async () => {
    mocked.readLog.mockRejectedValue('There is no log for iocharts yet.');
    render(
      <LogView
        workspace={workspace()}
        revision={0}
        onLogLevel={onLogLevel}
        onAction={() => undefined}
        onClose={() => undefined}
      />,
    );
    await screen.findByText('There is no log for iocharts yet.');
  });
});

describe('setting up the command-line tool', () => {
  beforeEach(() => {
    mocked.onCliInstallProgress.mockResolvedValue(() => undefined);
  });

  const info = (overrides: Partial<CliInfo>): CliInfo => ({
    found: true,
    path: '/Users/me/bin/crystal-lattice',
    version: '0.2.5',
    layout: 'python-runtime',
    problem: null,
    ...overrides,
  });

  it('tells what is happening while the tool is installed', () => {
    expect(progressText(null)).toBeNull();
    expect(
      progressText({
        step: 'downloading',
        version: '0.2.5',
        received: 34_200_000,
        total: 96_900_000,
      }),
    ).toBe('Downloading version 0.2.5: 34.2 MB of 96.9 MB');
    expect(
      progressText({ step: 'downloading', version: '0.2.5', received: 1000, total: null }),
    ).toBe('Downloading version 0.2.5: 0.0 MB');
    expect(progressText({ step: 'unpacking', version: '0.2.5' })).toBe('Unpacking version 0.2.5…');
    expect(progressText({ step: 'verifying', version: '0.2.5' })).toBe(
      'Checking that version 0.2.5 answers (its first start can take a minute or two)…',
    );
    expect(progressText({ step: 'linking', version: '0.2.5' })).toBe(
      'Putting version 0.2.5 in place…',
    );
  });

  it('offers the bundled copy when the application ships one', async () => {
    const onInstall = vi.fn().mockResolvedValue(undefined);
    render(
      <ToolSetup
        tool={info({ found: false, path: null, version: null, layout: null })}
        offer={{ bundled: true }}
        onInstall={onInstall}
        onUse={() => undefined}
        onChoose={() => undefined}
      />,
    );
    await screen.findByText('It was included with this installation; nothing is downloaded.');
    fireEvent.click(screen.getByRole('button', { name: 'Install' }));
    await waitFor(() => expect(onInstall).toHaveBeenCalledWith('bundled'));
  });

  it('says what is downloaded when nothing is included, and lets an existing one be chosen', async () => {
    const onInstall = vi.fn().mockResolvedValue(undefined);
    const onChoose = vi.fn();
    render(
      <ToolSetup
        tool={info({ found: false, path: null, version: null, layout: null })}
        offer={{ bundled: false }}
        onInstall={onInstall}
        onUse={() => undefined}
        onChoose={onChoose}
      />,
    );
    await screen.findByText('About 110 MB is downloaded.');
    fireEvent.click(screen.getByRole('button', { name: 'Choose an existing installation…' }));
    expect(onChoose).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Install' }));
    await waitFor(() => expect(onInstall).toHaveBeenCalledWith('download'));
  });

  it('names the tool that was found and where', async () => {
    render(
      <ToolSetup
        tool={info({ version: '0.2.5' })}
        offer={null}
        onInstall={async () => undefined}
        onUse={() => undefined}
        onChoose={() => undefined}
      />,
    );
    await screen.findByText(/Found the Crystal Lattice command-line tool, version 0.2.5/);
    expect(screen.getByText('at /Users/me/bin/crystal-lattice')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Use this' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Install' })).toBeNull();
  });
});

describe('the ways to connect', () => {
  const nobody = () => undefined;

  function panel(
    overrides: Partial<Workspace>,
    bridge: Parameters<typeof ConnectPanel>[0]['bridge'],
  ) {
    return (
      <ConnectPanel
        workspace={workspace(overrides)}
        bridge={bridge}
        busy={false}
        onCopy={nobody}
        onAllowNetwork={nobody}
        onAdvertise={nobody}
        onUseBridge={nobody}
        onSignIn={nobody}
        onSetUpBridge={nobody}
        onStart={nobody}
        onSaveNames={nobody}
        onOpenInstructions={nobody}
      />
    );
  }

  it('are listed with their names, and a way that is ready is marked so', () => {
    const { container, getByText } = render(
      panel(
        {
          reach: {
            localUrl: 'http://127.0.0.1:8123',
            networkUrl: 'http://10.0.0.7:8123',
            network: true,
            bonjour: true,
            bonjourName: 'iocharts',
            bonjourRegistered: false,
            bridgeEnabled: true,
            bridgeUrl: 'wss://b.example/ws/websocket',
            bridgeName: 'iocharts',
            bridgeState: 'connected',
          },
        },
        {
          configured: true,
          url: 'wss://b.example/ws/websocket',
          host: 'b.example',
          signIn: 'authenticated',
          problem: null,
        },
      ),
    );
    const titles = Array.from(container.querySelectorAll('h3')).map((node) => node.textContent);
    expect(titles).toEqual([
      'On this computer',
      'On this network, by address',
      'On this network, automatic discovery (experimental)',
      'From anywhere, through a bridge',
    ]);
    expect(container.querySelectorAll('.way-ready')).toHaveLength(4);
    expect(container.querySelectorAll('.way-off')).toHaveLength(0);
    expect(getByText('http://10.0.0.7:8123')).toBeTruthy();
    expect(getByText('The server could not register the name on this network yet.')).toBeTruthy();
    expect(container.textContent).toContain('Connected as “iocharts”');
  });

  it('say what is off, and each off way offers the one thing that turns it on', () => {
    const { container, getByRole, queryByRole } = render(panel({}, null));
    expect(container.querySelectorAll('.way-ready')).toHaveLength(1);
    expect(container.textContent).toContain('Looking for the bridge of this computer…');
    fireEvent.click(getByRole('button', { name: 'Allow other devices…' }));
    expect(getByRole('button', { name: 'Advertise… (experimental)' })).toBeTruthy();
    expect(queryByRole('button', { name: 'Use the bridge' })).toBeNull();
  });

  it('tell a stopped workspace to start, and let it start', () => {
    const started = vi.fn();
    const { getByRole } = render(
      <ConnectPanel
        workspace={workspace({ state: 'stopped', text: 'Stopped', address: null })}
        bridge={null}
        busy={false}
        onCopy={nobody}
        onAllowNetwork={nobody}
        onAdvertise={nobody}
        onUseBridge={nobody}
        onSignIn={nobody}
        onSetUpBridge={nobody}
        onStart={started}
        onSaveNames={nobody}
        onOpenInstructions={nobody}
      />,
    );
    fireEvent.click(getByRole('button', { name: 'Start' }));
    expect(started).toHaveBeenCalled();
  });
});

describe('the line about the bridge', () => {
  const base = {
    configured: true,
    url: 'wss://b.example/ws/websocket',
    host: 'b.example',
    signIn: null,
    problem: null,
  };

  it('says when no bridge is set up, and offers to set one up', () => {
    const { getByText, getByRole } = render(
      <BridgeLine
        overview={{ configured: false, url: null, host: null, signIn: null, problem: null }}
        toolFound
        busy={false}
        onSetUp={() => undefined}
        onChange={() => undefined}
        onSignIn={() => undefined}
      />,
    );
    expect(getByText('Bridge: not set up')).toBeTruthy();
    expect(getByRole('button', { name: 'Set up a bridge…' })).toBeTruthy();
  });

  it('says whether this computer is signed in', () => {
    const { rerender, getByTestId, queryByRole } = render(
      <BridgeLine
        overview={{ ...base, signIn: 'authenticated' }}
        toolFound
        busy={false}
        onSetUp={() => undefined}
        onChange={() => undefined}
        onSignIn={() => undefined}
      />,
    );
    expect(getByTestId('bridge-line').textContent).toBe(
      'Bridge: b.example, signed inChange bridge…',
    );
    expect(queryByRole('button', { name: 'Sign in to the bridge…' })).toBeNull();
    rerender(
      <BridgeLine
        overview={{ ...base, signIn: 'logged_out' }}
        toolFound
        busy={false}
        onSetUp={() => undefined}
        onChange={() => undefined}
        onSignIn={() => undefined}
      />,
    );
    expect(getByTestId('bridge-line').textContent).toContain('Bridge: b.example, not signed in');
    expect(queryByRole('button', { name: 'Sign in to the bridge…' })).toBeTruthy();
    rerender(
      <BridgeLine
        overview={{ ...base, signIn: null, problem: 'the tool did not say' }}
        toolFound
        busy={false}
        onSetUp={() => undefined}
        onChange={() => undefined}
        onSignIn={() => undefined}
      />,
    );
    expect(getByTestId('bridge-line').textContent).toContain('the sign-in state could not be read');
  });

  it('names the actions as the user reads them', () => {
    expect(actionLabel('connect')).toBe('Connect…');
    expect(actionLabel('reinstall')).toBe('Reinstall the service');
  });
});

describe('adding a workspace with the bridge', () => {
  it('offers the bridge only once this computer has one', async () => {
    mocked.pickFolder.mockResolvedValue(null);
    const onInstall = vi.fn();
    const { rerender, queryByTestId, getByTestId, getByText, getByRole } = render(
      <AddWorkspaceDialog
        open
        bridgeConfigured={false}
        onSetUpBridge={() => undefined}
        workspaces={[]}
        installing={null}
        onInstall={onInstall}
        onClose={() => undefined}
      />,
    );
    expect(queryByTestId('workspace-bridge')).toBeNull();
    expect(getByText(/this computer needs a bridge/)).toBeTruthy();
    expect(getByRole('button', { name: 'Set up a bridge…' })).toBeTruthy();
    rerender(
      <AddWorkspaceDialog
        open
        bridgeConfigured
        onSetUpBridge={() => undefined}
        workspaces={[]}
        installing={null}
        onInstall={onInstall}
        onClose={() => undefined}
      />,
    );
    expect(getByTestId('workspace-bridge')).toBeTruthy();
    expect(getByText('Advertise it on this network (experimental)')).toBeTruthy();
  });
});
