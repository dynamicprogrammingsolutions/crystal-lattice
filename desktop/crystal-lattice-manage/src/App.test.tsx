import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  api,
  type AppSettings,
  type BridgeOverview,
  type CliInfo,
  type CliInstallProgress,
  type Reach,
  type SignInEvent,
  type Workspace,
} from './api';

vi.mock('./api', () => ({
  LOG_LEVELS: ['DEBUG', 'INFO', 'WARNING', 'ERROR'],
  api: {
    listWorkspaces: vi.fn(),
    cliInfo: vi.fn(),
    installWorkspace: vi.fn(),
    reinstallWorkspace: vi.fn(),
    serviceAction: vi.fn(),
    openExternal: vi.fn(),
    bridgeOverview: vi.fn(),
    bridgeDefaultAddress: vi.fn(),
    bridgeCheck: vi.fn(),
    bridgeSetAddress: vi.fn(),
    bridgeClearAddress: vi.fn(),
    bridgeSignIn: vi.fn(),
    bridgeCancelSignIn: vi.fn(),
    restartBridgeWorkspaces: vi.fn(),
    readLog: vi.fn(),
    revealLogFile: vi.fn(),
    copyText: vi.fn(),
    setLogLevel: vi.fn(),
    pickFolder: vi.fn(),
    confirm: vi.fn(),
    chooseCli: vi.fn(),
    setupOffer: vi.fn(),
    installCli: vi.fn(),
    settings: vi.fn(),
    setStartAtSignIn: vi.fn(),
    setDockIcon: vi.fn(),
    completeFirstRun: vi.fn(),
    openMobileInstructions: vi.fn(),
    onWorkspacesChanged: vi.fn(),
    onShowAdd: vi.fn(),
    onShowLog: vi.fn(),
    onNotice: vi.fn(),
    onCliInstallProgress: vi.fn(),
    onShowSettings: vi.fn(),
    onShowSetup: vi.fn(),
    onShowConnect: vi.fn(),
    onBridgeSignIn: vi.fn(),
  },
}));

import { App } from './App';

const mocked = vi.mocked(api);

const tool: CliInfo = {
  found: true,
  path: '/Users/me/bin/crystal-lattice',
  version: '0.2.4',
  layout: 'python-runtime',
  problem: null,
};
const none: CliInfo = {
  found: false,
  path: null,
  version: null,
  layout: null,
  problem: null,
};

function workspace(overrides: Partial<Workspace> = {}): Workspace {
  return {
    name: 'iocharts',
    folder: '/Users/me/Dev/iocharts',
    state: 'stopped',
    text: 'Stopped',
    address: null,
    actions: ['connect', 'start', 'restart', 'logs'],
    logFile: '/Users/me/.crystal/services/iocharts/service.log',
    logLevel: null,
    applicationLogFile: '/Users/me/Dev/iocharts/.crystal/crystal.log',
    reach: reach(),
    ...overrides,
  };
}

/** How a workspace on this computer only can be reached. */
function reach(overrides: Partial<Reach> = {}): Reach {
  return {
    localUrl: 'http://127.0.0.1:8123',
    networkUrl: null,
    network: false,
    bonjour: false,
    bonjourName: 'iocharts',
    bonjourRegistered: null,
    bridgeEnabled: false,
    bridgeUrl: null,
    bridgeName: null,
    bridgeState: null,
    ...overrides,
  };
}

const noBridge: BridgeOverview = {
  configured: false,
  url: null,
  host: null,
  signIn: null,
  problem: null,
};

const demoBridge: BridgeOverview = {
  configured: true,
  url: 'wss://bridgedemo.crystallattice.dev/ws/websocket',
  host: 'bridgedemo.crystallattice.dev',
  signIn: 'logged_out',
  problem: null,
};

/** What the window subscribes to, so a test can play the application. */
let handlers: {
  workspacesChanged: () => void;
  showAdd: () => void;
  showLog: (name: string) => void;
  notice: (text: string) => void;
  cliInstallProgress: (progress: CliInstallProgress) => void;
  showSettings: () => void;
  showSetup: () => void;
  showConnect: (name: string) => void;
  bridgeSignIn: (event: SignInEvent) => void;
};

/** The settings of an installation whose first run is over. */
const done: AppSettings = {
  startAtSignIn: false,
  startAtSignInDefault: false,
  firstRunDone: true,
  cliPath: null,
  dockIcon: false,
  dockIconFollowsSetting: false,
};

beforeEach(() => {
  vi.clearAllMocks();
  handlers = {
    workspacesChanged: () => undefined,
    showAdd: () => undefined,
    showLog: () => undefined,
    notice: () => undefined,
    cliInstallProgress: () => undefined,
    showSettings: () => undefined,
    showSetup: () => undefined,
    showConnect: () => undefined,
    bridgeSignIn: () => undefined,
  };
  const unlisten = () => vi.fn();
  mocked.onWorkspacesChanged.mockImplementation(async (handler) => {
    handlers.workspacesChanged = handler;
    return unlisten();
  });
  mocked.onShowAdd.mockImplementation(async (handler) => {
    handlers.showAdd = handler;
    return unlisten();
  });
  mocked.onShowLog.mockImplementation(async (handler) => {
    handlers.showLog = handler;
    return unlisten();
  });
  mocked.onNotice.mockImplementation(async (handler) => {
    handlers.notice = handler;
    return unlisten();
  });
  mocked.onCliInstallProgress.mockImplementation(async (handler) => {
    handlers.cliInstallProgress = handler;
    return unlisten();
  });
  mocked.onShowSettings.mockImplementation(async (handler) => {
    handlers.showSettings = handler;
    return unlisten();
  });
  mocked.onShowSetup.mockImplementation(async (handler) => {
    handlers.showSetup = handler;
    return unlisten();
  });
  mocked.onShowConnect.mockImplementation(async (handler) => {
    handlers.showConnect = handler;
    return unlisten();
  });
  mocked.onBridgeSignIn.mockImplementation(async (handler) => {
    handlers.bridgeSignIn = handler;
    return unlisten();
  });
  mocked.bridgeOverview.mockResolvedValue(noBridge);
  mocked.bridgeSignIn.mockResolvedValue(undefined);
  mocked.bridgeCancelSignIn.mockResolvedValue(undefined);
  mocked.bridgeDefaultAddress.mockResolvedValue('wss://bridgedemo.crystallattice.dev/ws/websocket');
  mocked.listWorkspaces.mockResolvedValue([]);
  mocked.cliInfo.mockResolvedValue(tool);
  mocked.settings.mockResolvedValue(done);
  mocked.setupOffer.mockResolvedValue({ bundled: false });
  mocked.pickFolder.mockResolvedValue(null);
  mocked.setStartAtSignIn.mockImplementation(async (enabled) => enabled);
});

describe('the window', () => {
  it('lists the workspaces and names the tool in use', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace(), workspace({ name: 'demo' })]);
    render(<App />);
    expect(await screen.findAllByRole('row')).toHaveLength(3);
    expect(screen.getByText('/Users/me/bin/crystal-lattice')).toBeTruthy();
    expect(screen.getByTestId('tool-line').textContent).toContain('Command-line tool 0.2.4:');
  });

  it('says when the tool does not tell its version', async () => {
    mocked.cliInfo.mockResolvedValue({ ...tool, version: null });
    render(<App />);
    await screen.findByText(/version unknown/);
  });

  it('sets a log level from the log view and shows the service command note', async () => {
    const note =
      'applies when the server starts again: crystal-lattice service restart --name iocharts';
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.readLog.mockResolvedValue('log');
    mocked.setLogLevel.mockResolvedValue({ ok: true, message: note });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Logs' }));
    await screen.findByText('log');
    fireEvent.change(screen.getByLabelText('Log level'), { target: { value: 'DEBUG' } });
    // Beside the choice, and in the window's message line.
    expect((await screen.findAllByText(note)).length).toBe(2);
    expect(mocked.setLogLevel).toHaveBeenCalledWith('iocharts', 'DEBUG');
  });

  it('says so when no command-line tool was found', async () => {
    mocked.cliInfo.mockResolvedValue(none);
    render(<App />);
    await screen.findByText('The Crystal Lattice command-line tool was not found.');
    // Without a tool, the settings offer to install or choose one.
    expect(screen.getByRole('button', { name: 'Set up…' })).toBeTruthy();
    // The line about the bridge says the same, and offers nothing until there is a tool.
    expect(screen.getByTestId('bridge-line').textContent).toBe(
      'Bridge: the command-line tool was not found',
    );
  });

  it('opens the settings, and the tray can ask for them', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Settings' }));
    await screen.findByRole('heading', { name: 'Settings' });
    fireEvent.click(screen.getByRole('button', { name: 'Back' }));
    await screen.findByRole('button', { name: 'Add workspace…' });
    handlers.showSettings();
    await screen.findByRole('heading', { name: 'Settings' });
  });

  it('switches starting at sign-in from the settings', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Settings' }));
    const box = (await screen.findByRole('checkbox', {
      name: 'Start Crystal Lattice Manage when I sign in',
    })) as HTMLInputElement;
    expect(box.checked).toBe(false);
    fireEvent.click(box);
    await waitFor(() => expect(mocked.setStartAtSignIn).toHaveBeenCalledWith(true));
  });

  it('offers the Dock icon only where the setting decides', async () => {
    mocked.settings.mockResolvedValue({ ...done, dockIconFollowsSetting: true });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Settings' }));
    const box = (await screen.findByRole('checkbox', {
      name: 'Show Crystal Lattice Manage in the Dock',
    })) as HTMLInputElement;
    expect(box.checked).toBe(false);
    fireEvent.click(box);
    await waitFor(() => expect(mocked.setDockIcon).toHaveBeenCalledWith(true));
  });

  it('offers no Dock icon where the build or the system decides', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Settings' }));
    await screen.findByRole('checkbox', {
      name: 'Start Crystal Lattice Manage when I sign in',
    });
    expect(
      screen.queryByRole('checkbox', { name: 'Show Crystal Lattice Manage in the Dock' }),
    ).toBeNull();
  });

  it('shows the first run when the settings say it was not done, and it can be skipped', async () => {
    mocked.settings.mockResolvedValue({ ...done, firstRunDone: false });
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    render(<App />);
    await screen.findByText(/keeps a server running for each of your workspaces/);
    expect(screen.queryByRole('row')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Get started' }));
    await screen.findByText(/Found the Crystal Lattice command-line tool, version 0.2.4/);
    fireEvent.click(screen.getByRole('button', { name: 'Use this' }));
    await screen.findByText('Choose a folder to run as your first workspace.');
    fireEvent.click(screen.getByRole('button', { name: 'Skip the first run' }));
    await waitFor(() => expect(mocked.completeFirstRun).toHaveBeenCalled());
    expect(await screen.findAllByRole('row')).toHaveLength(2);
  });

  it('walks the first run to how to connect and start at sign-in', async () => {
    mocked.settings.mockResolvedValue({
      ...done,
      firstRunDone: false,
      startAtSignInDefault: true,
    });
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on 127.0.0.1:9000',
        address: 'http://127.0.0.1:9000',
        reach: reach({ localUrl: 'http://127.0.0.1:9000' }),
      }),
    ]);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Get started' }));
    await screen.findByText(/Found the Crystal Lattice command-line tool/);
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    await screen.findByText('Choose a folder to run as your first workspace.');
    // A folder chosen here opens the add-workspace dialog on that folder.
    mocked.pickFolder.mockResolvedValue('/Users/me/Dev/iocharts');
    fireEvent.click(screen.getByRole('button', { name: 'Choose folder' }));
    await screen.findByRole('dialog', { name: 'Add a workspace' });
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    // The step is the same panel as "Connect…": the address on this computer is
    // labelled as the desktop application's, never as a phone's.
    await screen.findByTestId('connect-panel');
    expect(screen.getByText('http://127.0.0.1:9000')).toBeTruthy();
    expect(screen.getByText(/For Crystal Lattice Control Desktop on this computer/)).toBeTruthy();
    fireEvent.click(
      screen.getByRole('button', { name: 'Instructions for Crystal Lattice Control' }),
    );
    await waitFor(() => expect(mocked.openMobileInstructions).toHaveBeenCalled());
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    // The preset's default is offered until the user says otherwise.
    const box = (await screen.findByRole('checkbox', {
      name: 'Start Crystal Lattice Manage when I sign in',
    })) as HTMLInputElement;
    expect(box.checked).toBe(true);
    fireEvent.click(box);
    await waitFor(() => expect(mocked.setStartAtSignIn).toHaveBeenCalledWith(false));
    fireEvent.click(screen.getByRole('button', { name: 'Finish' }));
    await screen.findAllByRole('row');
    expect(mocked.completeFirstRun).toHaveBeenCalled();
  });

  it('installs the tool from the bundled archive when none was found', async () => {
    mocked.settings.mockResolvedValue({ ...done, firstRunDone: false });
    mocked.cliInfo.mockResolvedValue(none);
    mocked.setupOffer.mockResolvedValue({ bundled: true });
    mocked.installCli.mockResolvedValue({
      ok: true,
      message:
        'Installed the Crystal Lattice command-line tool, version 0.2.5, at /Users/me/.local/opt/crystal-lattice-cli/current/bin/crystal-lattice.',
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Get started' }));
    await screen.findByText('It was included with this installation; nothing is downloaded.');
    expect(screen.queryByText('About 110 MB is downloaded.')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Install' }));
    await screen.findByText(/Installed the Crystal Lattice command-line tool, version 0.2.5/);
    expect(mocked.installCli).toHaveBeenCalledWith('bundled');
  });

  it('says what a failed installation says, and leaves it at that', async () => {
    mocked.settings.mockResolvedValue({ ...done, firstRunDone: false });
    mocked.cliInfo.mockResolvedValue(none);
    const failure =
      'Version 0.2.4 of the command-line tool could not be used. Version 0.2.4 has no `service` command, which this application needs. Nothing installed before was changed.';
    mocked.installCli.mockResolvedValue({ ok: false, message: failure });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Get started' }));
    await screen.findByText('About 110 MB is downloaded.');
    fireEvent.click(screen.getByRole('button', { name: 'Install' }));
    await screen.findByText(failure);
    expect(mocked.installCli).toHaveBeenCalledWith('download');
    // The first run stays, and the tool is still not found.
    expect(screen.getByRole('button', { name: 'Install' })).toBeTruthy();
  });

  it('explains a tool that is too old to be used', async () => {
    const older =
      'The Crystal Lattice command-line tool at "/Users/me/bin/crystal-lattice" is an older release without the `service` command. Install a current release, or choose another.';
    mocked.cliInfo.mockResolvedValue({ ...none, problem: older });
    render(<App />);
    await screen.findByText(older);
    expect(screen.queryByText('The Crystal Lattice command-line tool was not found.')).toBeNull();
  });

  it('runs an action through the service command and shows what it says', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.serviceAction.mockResolvedValue({ ok: true, message: 'HTTP health check passed' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Start' }));
    await screen.findByText('HTTP health check passed');
    expect(mocked.serviceAction).toHaveBeenCalledWith('iocharts', 'start');
  });

  it('shows a failure in the words of the service command', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.serviceAction.mockResolvedValue({
      ok: false,
      message: 'the service did not become healthy within 30s',
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Start' }));
    await screen.findByText('the service did not become healthy within 30s');
  });

  it('asks before removing a workspace and keeps it when the user cancels', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.confirm.mockResolvedValue(false);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Remove…' }));
    await waitFor(() => expect(mocked.confirm).toHaveBeenCalled());
    expect(mocked.serviceAction).not.toHaveBeenCalled();
  });

  it('removes a workspace once the user confirms', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.confirm.mockResolvedValue(true);
    mocked.serviceAction.mockResolvedValue({ ok: true, message: '' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Remove…' }));
    await waitFor(() => expect(mocked.serviceAction).toHaveBeenCalledWith('iocharts', 'remove'));
    expect(mocked.confirm.mock.calls[0][2]).toBe('Remove');
  });

  it('puts a running workspace address on the clipboard', async () => {
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
        actions: ['stop', 'restart', 'copy_address', 'logs'],
      }),
    ]);
    mocked.copyText.mockResolvedValue(undefined);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Copy address' }));
    await screen.findByText('http://127.0.0.1:8123 is on the clipboard.');
    expect(mocked.copyText).toHaveBeenCalledWith('http://127.0.0.1:8123');
  });

  it('shows a failure that happened in the tray', async () => {
    render(<App />);
    await screen.findByText('/Users/me/bin/crystal-lattice');
    handlers.notice('iocharts: the service did not become healthy within 30s');
    await screen.findByText('iocharts: the service did not become healthy within 30s');
  });

  it('opens the add-workspace dialog when the tray asks for it', async () => {
    render(<App />);
    await screen.findByText('/Users/me/bin/crystal-lattice');
    handlers.showAdd();
    await screen.findByRole('dialog');
  });

  it('opens a workspace log when the tray asks for it', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    mocked.readLog.mockResolvedValue('[service iocharts] supervisor pid=1 starting');
    render(<App />);
    await screen.findByRole('button', { name: 'Logs' });
    handlers.showLog('iocharts');
    await screen.findByText('[service iocharts] supervisor pid=1 starting');
  });

  it('lists the workspaces again when the application says they changed', async () => {
    render(<App />);
    await screen.findByText('/Users/me/bin/crystal-lattice');
    const before = mocked.listWorkspaces.mock.calls.length;
    handlers.workspacesChanged();
    await waitFor(() => expect(mocked.listWorkspaces.mock.calls.length).toBeGreaterThan(before));
  });

  it('installs a workspace with what was entered and shows the result', async () => {
    mocked.installWorkspace.mockResolvedValue({ ok: true, message: 'HTTP health check passed' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Add workspace…' }));
    fireEvent.change(await screen.findByLabelText('Folder'), {
      target: { value: '/Users/me/Dev/iocharts' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Install and start' }));
    await waitFor(() =>
      expect(mocked.installWorkspace).toHaveBeenCalledWith({
        folder: '/Users/me/Dev/iocharts',
        name: 'iocharts',
        port: null,
        network: false,
        bonjour: false,
        bridge: false,
        bonjourServiceName: '',
        bridgeDisplayName: '',
      }),
    );
    await screen.findByText('HTTP health check passed');
  });
});

describe('connecting from other devices', () => {
  it('offers Connect… for a workspace and never gives a phone the address on this computer', async () => {
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
        actions: ['connect', 'stop', 'logs'],
        reach: reach({
          network: true,
          networkUrl: 'http://192.168.1.20:8123',
          bonjour: true,
          bonjourName: 'iocharts',
          bonjourRegistered: true,
        }),
      }),
    ]);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Connect…' }));
    const panel = await screen.findByTestId('connect-panel');
    expect(panel.textContent).toContain('Connect to iocharts');
    expect(panel.textContent).toContain('For Crystal Lattice Control Desktop on this computer');
    expect(panel.textContent).toContain('http://192.168.1.20:8123');
    expect(screen.getAllByText('On this network, automatic discovery (experimental)')).toHaveLength(
      1,
    );
    expect(panel.textContent).toContain('Automatic discovery, then “iocharts”');
    // The address on this computer is labelled as such, wherever it appears.
    expect(panel.textContent).not.toContain('Connect from your phone');
  });

  it('says why a way is off and turns it on only after asking', async () => {
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
      }),
    ]);
    mocked.confirm.mockResolvedValue(false);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Connect…' }));
    const panel = await screen.findByTestId('connect-panel');
    expect(panel.textContent).toContain('This workspace listens on this computer only.');
    expect(panel.textContent).toContain('This workspace is not advertised.');
    expect(panel.textContent).toContain('No bridge is set up for this computer.');
    const allow = screen.getByRole('button', { name: 'Allow other devices…' });
    fireEvent.click(allow);
    await waitFor(() => expect(mocked.confirm).toHaveBeenCalled());
    expect(mocked.confirm.mock.calls[0][0]).toBe('Restart iocharts?');
    expect(mocked.confirm.mock.calls[0][2]).toBe('Restart');
    expect(mocked.reinstallWorkspace).not.toHaveBeenCalled();

    mocked.confirm.mockResolvedValue(true);
    mocked.reinstallWorkspace.mockResolvedValue({ ok: true, message: 'HTTP health check passed' });
    fireEvent.click(screen.getByRole('button', { name: 'Allow other devices…' }));
    await waitFor(() =>
      expect(mocked.reinstallWorkspace).toHaveBeenCalledWith('iocharts', {
        network: true,
        bonjour: null,
        bridge: null,
        bonjourServiceName: null,
        bridgeDisplayName: null,
        port: null,
      }),
    );
  });

  it('offers the bridge once this computer has one', async () => {
    mocked.bridgeOverview.mockResolvedValue(demoBridge);
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
      }),
    ]);
    mocked.confirm.mockResolvedValue(true);
    mocked.reinstallWorkspace.mockResolvedValue({ ok: true, message: '' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Connect…' }));
    const panel = await screen.findByTestId('connect-panel');
    expect(await waitFor(() => panel.textContent)).toContain(
      'This workspace does not use the bridge bridgedemo.crystallattice.dev.',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Use the bridge' }));
    await waitFor(() =>
      expect(mocked.reinstallWorkspace).toHaveBeenCalledWith(
        'iocharts',
        expect.objectContaining({ bridge: true, network: null, bonjour: null }),
      ),
    );
  });

  it('signs in for the computer, and for one workspace only when the computer is signed in', async () => {
    mocked.bridgeOverview.mockResolvedValue({ ...demoBridge, signIn: 'logged_out' });
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
        reach: reach({
          bridgeEnabled: true,
          bridgeUrl: demoBridge.url,
          bridgeState: 'sign_in_required',
        }),
      }),
    ]);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Connect…' }));
    await screen.findByTestId('connect-panel');
    fireEvent.click(await screen.findByRole('button', { name: 'Sign in…' }));
    await waitFor(() => expect(mocked.bridgeSignIn).toHaveBeenCalledWith(null));
  });

  it('asks for the sign-in for one workspace when only it still needs one', async () => {
    mocked.bridgeOverview.mockResolvedValue({ ...demoBridge, signIn: 'authenticated' });
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'running',
        text: 'Running on http://127.0.0.1:8123',
        address: 'http://127.0.0.1:8123',
        reach: reach({
          bridgeEnabled: true,
          bridgeUrl: demoBridge.url,
          bridgeState: 'sign_in_required',
        }),
      }),
    ]);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Connect…' }));
    const panel = await screen.findByTestId('connect-panel');
    expect(panel.textContent).toContain('This workspace keeps a sign-in of its own');
    fireEvent.click(screen.getByRole('button', { name: 'Sign in…' }));
    await waitFor(() => expect(mocked.bridgeSignIn).toHaveBeenCalledWith('/Users/me/Dev/iocharts'));
    act(() =>
      handlers.bridgeSignIn({
        state: 'pending',
        url: 'https://idp.example/x',
        code: 'ABCD-EFGH',
        requiresUserCode: true,
        error: null,
        workspace: null,
        done: false,
      }),
    );
    expect((await screen.findByTestId('bridge-sign-in')).textContent).toContain(
      'https://idp.example/x',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Open browser' }));
    expect(mocked.openExternal).toHaveBeenCalledWith('https://idp.example/x');
    act(() =>
      handlers.bridgeSignIn({
        state: 'authenticated',
        url: null,
        code: null,
        requiresUserCode: null,
        error: null,
        workspace: null,
        done: true,
      }),
    );
    expect(await screen.findByText('Signed in to the bridge.')).toBeTruthy();
    expect(screen.queryByTestId('bridge-sign-in')).toBeNull();
  });

  it('cancels a sign-in that is left', async () => {
    mocked.bridgeOverview.mockResolvedValue(demoBridge);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Sign in to the bridge…' }));
    await waitFor(() => expect(mocked.bridgeSignIn).toHaveBeenCalledWith(null));
    act(() =>
      handlers.bridgeSignIn({
        state: 'pending',
        url: 'https://idp.example/x',
        code: null,
        requiresUserCode: false,
        error: null,
        workspace: null,
        done: false,
      }),
    );
    screen.getByTestId('bridge-sign-in');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(mocked.bridgeCancelSignIn).toHaveBeenCalled();
  });

  it('shows the bridge of this computer on the main window', async () => {
    mocked.bridgeOverview.mockResolvedValue(noBridge);
    render(<App />);
    const line = await screen.findByTestId('bridge-line');
    await waitFor(() => expect(line.textContent).toContain('Bridge: not set up'));
    expect(screen.getByRole('button', { name: 'Set up a bridge…' })).toBeTruthy();
  });

  it('sets a bridge address only when the user saves it, after checking it', async () => {
    mocked.bridgeOverview.mockResolvedValue(noBridge);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Set up a bridge…' }));
    const field = (await screen.findByLabelText('Bridge address')) as HTMLInputElement;
    // Nothing is filled in on its own.
    expect(field.value).toBe('');
    fireEvent.click(screen.getByRole('button', { name: 'Use default' }));
    await waitFor(() =>
      expect(field.value).toBe('wss://bridgedemo.crystallattice.dev/ws/websocket'),
    );
    expect(mocked.bridgeSetAddress).not.toHaveBeenCalled();
    mocked.bridgeCheck.mockResolvedValue({
      url: 'wss://bridgedemo.crystallattice.dev/ws/websocket',
      reachable: false,
      error: 'no bridge answered',
      signIn: null,
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await screen.findByText('no bridge answered');
    expect(mocked.bridgeSetAddress).not.toHaveBeenCalled();
    mocked.bridgeCheck.mockResolvedValue({
      url: 'wss://bridgedemo.crystallattice.dev/ws/websocket',
      reachable: true,
      error: null,
      signIn: 'an account',
    });
    mocked.bridgeSetAddress.mockResolvedValue(demoBridge);
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(
      await screen.findByText(/Saved. This bridge signs people in with an account./),
    ).toBeTruthy();
    expect(mocked.bridgeSetAddress).toHaveBeenCalledWith(
      'wss://bridgedemo.crystallattice.dev/ws/websocket',
    );
    expect((await screen.findByTestId('bridge-line')).textContent).toContain(
      'Bridge: bridgedemo.crystallattice.dev, not signed in',
    );
  });

  it('opens the ways to connect from the tray', async () => {
    mocked.listWorkspaces.mockResolvedValue([workspace()]);
    render(<App />);
    await screen.findAllByRole('row');
    act(() => handlers.showConnect('iocharts'));
    expect((await screen.findByTestId('connect-panel')).textContent).toContain(
      'Connect to iocharts',
    );
  });

  it('offers to install the service again when the recorded tool is gone', async () => {
    mocked.listWorkspaces.mockResolvedValue([
      workspace({
        state: 'needs_attention',
        text: 'The command-line tool this workspace was installed with is gone; install the service again',
        address: null,
        actions: ['reinstall', 'connect', 'logs', 'remove'],
      }),
    ]);
    mocked.confirm.mockResolvedValue(true);
    mocked.reinstallWorkspace.mockResolvedValue({ ok: true, message: 'HTTP health check passed' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Reinstall the service' }));
    await waitFor(() => expect(mocked.reinstallWorkspace).toHaveBeenCalled());
    expect(mocked.confirm.mock.calls[0][0]).toBe('Restart iocharts?');
  });
});
