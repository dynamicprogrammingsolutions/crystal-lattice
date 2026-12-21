import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  api,
  type AppSettings,
  type CliInfo,
  type CliInstallProgress,
  type Workspace,
} from './api';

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
    setupOffer: vi.fn(),
    installCli: vi.fn(),
    settings: vi.fn(),
    setStartAtSignIn: vi.fn(),
    completeFirstRun: vi.fn(),
    openMobileInstructions: vi.fn(),
    onWorkspacesChanged: vi.fn(),
    onShowAdd: vi.fn(),
    onShowLog: vi.fn(),
    onNotice: vi.fn(),
    onCliInstallProgress: vi.fn(),
    onShowSettings: vi.fn(),
    onShowSetup: vi.fn(),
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
    actions: ['start', 'restart', 'logs'],
    logFile: '/Users/me/.crystal/services/iocharts/service.log',
    logLevel: null,
    applicationLogFile: '/Users/me/Dev/iocharts/.crystal/crystal.log',
    ...overrides,
  };
}

/** What the window subscribes to, so a test can play the application. */
let handlers: {
  workspacesChanged: () => void;
  showAdd: () => void;
  showLog: (name: string) => void;
  notice: (text: string) => void;
  cliInstallProgress: (progress: CliInstallProgress) => void;
  showSettings: () => void;
  showSetup: () => void;
};

/** The settings of an installation whose first run is over. */
const done: AppSettings = {
  startAtSignIn: false,
  startAtSignInDefault: false,
  firstRunDone: true,
  cliPath: null,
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
    await screen.findByText('http://127.0.0.1:9000');
    fireEvent.click(screen.getByRole('button', { name: 'Instructions for the mobile app' }));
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
      }),
    );
    await screen.findByText('HTTP health check passed');
  });
});
