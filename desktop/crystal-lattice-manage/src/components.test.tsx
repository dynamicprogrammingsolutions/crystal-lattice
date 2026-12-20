import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { api, type Workspace, type WorkspaceAction } from './api';
import { actionLabel, folderName, parsePort, slugify } from './words';

vi.mock('./api', () => ({
  api: {
    listWorkspaces: vi.fn(),
    cliInfo: vi.fn(),
    installWorkspace: vi.fn(),
    serviceAction: vi.fn(),
    readLog: vi.fn(),
    revealLogFile: vi.fn(),
    copyText: vi.fn(),
    pickFolder: vi.fn(),
    confirm: vi.fn(),
    chooseCli: vi.fn(),
    onWorkspacesChanged: vi.fn(),
    onShowAdd: vi.fn(),
    onShowLog: vi.fn(),
    onNotice: vi.fn(),
  },
}));

import { AddWorkspaceDialog } from './components/AddWorkspaceDialog';
import { LogView } from './components/LogView';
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
      }),
    );
  });

  it('refuses a port that is not one and does not install', async () => {
    const onInstall = vi.fn();
    render(
      <AddWorkspaceDialog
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
  it('reads the log of its workspace and can show the file', async () => {
    mocked.readLog.mockResolvedValue('[service iocharts] supervisor pid=1 starting');
    mocked.revealLogFile.mockResolvedValue(undefined);
    const onClose = vi.fn();
    render(<LogView workspace={workspace()} revision={0} onClose={onClose} />);
    await screen.findByText('[service iocharts] supervisor pid=1 starting');
    expect(mocked.readLog).toHaveBeenCalledWith('iocharts', 200);
    fireEvent.click(screen.getByRole('button', { name: 'Open log file' }));
    await waitFor(() => expect(mocked.revealLogFile).toHaveBeenCalledWith('iocharts'));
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
          <LogView workspace={workspace()} revision={revision} onClose={() => undefined} />
        </>
      );
    }
    render(<Follow />);
    await screen.findByText('first');
    fireEvent.click(screen.getByRole('button', { name: 'refresh' }));
    await waitFor(() => expect(mocked.readLog).toHaveBeenCalledTimes(2));
  });

  it('shows why a log could not be read', async () => {
    mocked.readLog.mockRejectedValue('There is no log for iocharts yet.');
    render(<LogView workspace={workspace()} revision={0} onClose={() => undefined} />);
    await screen.findByText('There is no log for iocharts yet.');
  });
});
