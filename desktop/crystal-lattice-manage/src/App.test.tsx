import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { api, type CliInfo, type Workspace } from './api';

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
    onWorkspacesChanged: vi.fn(),
    onShowAdd: vi.fn(),
    onShowLog: vi.fn(),
    onNotice: vi.fn(),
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
};

beforeEach(() => {
  vi.clearAllMocks();
  handlers = {
    workspacesChanged: () => undefined,
    showAdd: () => undefined,
    showLog: () => undefined,
    notice: () => undefined,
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
  mocked.listWorkspaces.mockResolvedValue([]);
  mocked.cliInfo.mockResolvedValue(tool);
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
    expect(screen.getByRole('button', { name: 'Choose…' })).toBeTruthy();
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
