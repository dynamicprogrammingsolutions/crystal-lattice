import { useState } from 'react';

import { api, type InstallRequest, type Workspace } from '../api';
import { folderName, parsePort, slugify } from '../words';

interface Props {
  open: boolean;
  /** A folder chosen before the dialog opened, as in the first run. */
  initialFolder?: string;
  workspaces: Workspace[];
  /** The workspace whose installation the application is waiting for. */
  installing: { folder: string; name: string } | null;
  /** Whether this computer has a bridge address; the checkbox is offered only then. */
  bridgeConfigured: boolean;
  onSetUpBridge: () => void;
  onInstall: (request: InstallRequest) => Promise<void>;
  onClose: () => void;
}

interface Draft {
  folder: string;
  name: string;
  port: string;
  network: boolean;
  bonjour: boolean;
  bridge: boolean;
  bonjourServiceName: string;
  bridgeDisplayName: string;
}

const EMPTY: Draft = {
  folder: '',
  name: '',
  port: '',
  network: false,
  bonjour: false,
  bridge: false,
  bonjourServiceName: '',
  bridgeDisplayName: '',
};

/** What is wrong with the draft, in words; null when it can be installed. */
function problem(draft: Draft, workspaces: Workspace[]): string | null {
  if (draft.folder.trim() === '') {
    return 'Choose a folder.';
  }
  if (draft.name.trim() === '') {
    return 'Give the workspace a name.';
  }
  const existing = workspaces.find((workspace) => workspace.folder === draft.folder.trim());
  if (existing) {
    return `This folder already has a service: ${existing.name}.`;
  }
  if (workspaces.some((workspace) => workspace.name === draft.name.trim())) {
    return `A service named ${draft.name.trim()} already exists.`;
  }
  const port = parsePort(draft.port);
  return typeof port === 'string' ? port : null;
}

/**
 * Asks for a folder, a name, a port, and whether other devices may reach the
 * server, then installs the workspace's service and follows the result.
 */
export function AddWorkspaceDialog({
  open,
  initialFolder,
  workspaces,
  installing,
  bridgeConfigured,
  onSetUpBridge,
  onInstall,
  onClose,
}: Props) {
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [choosing, setChoosing] = useState(false);

  // A dialog that opens again starts empty. The reset happens while
  // rendering the change, not in an effect, so the first frame of the open
  // dialog is already empty.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) {
      setDraft(
        initialFolder === undefined
          ? EMPTY
          : { ...EMPTY, folder: initialFolder, name: slugify(folderName(initialFolder)) ?? '' },
      );
      setError(null);
    }
  }

  if (!open) {
    return null;
  }

  const follow = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));

  const chooseFolder = async () => {
    setChoosing(true);
    try {
      const folder = await api.pickFolder();
      if (folder !== null) {
        follow({ folder, name: slugify(folderName(folder)) ?? '' });
        setError(null);
      }
    } catch (reason) {
      setError(String(reason));
    } finally {
      setChoosing(false);
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found = problem(draft, workspaces);
    if (found !== null) {
      setError(found);
      return;
    }
    const port = parsePort(draft.port);
    try {
      await onInstall({
        folder: draft.folder.trim(),
        name: draft.name.trim(),
        port: typeof port === 'number' ? port : null,
        network: draft.network,
        bonjour: draft.bonjour,
        bridge: draft.bridge,
        bonjourServiceName: draft.bonjourServiceName.trim(),
        bridgeDisplayName: draft.bridgeDisplayName.trim(),
      });
    } catch (reason) {
      setError(String(reason));
    }
  };

  // While the application waits for the new server, the workspace is listed
  // like any other, so its state is shown from the list.
  const starting =
    installing !== null
      ? workspaces.find(
          (workspace) =>
            workspace.name === installing.name || workspace.folder === installing.folder,
        )
      : undefined;

  return (
    <div className="dialog-backdrop" role="presentation">
      <form
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-workspace-title"
        onSubmit={(event) => void submit(event)}
      >
        <h2 id="add-workspace-title">Add a workspace</h2>
        {installing === null ? (
          <>
            <p className="secondary">
              The workspace&apos;s server runs as a service: it starts when you sign in and restarts
              after a crash.
            </p>
            <div className="field">
              <label htmlFor="workspace-folder">Folder</label>
              <div className="field-row">
                <input
                  id="workspace-folder"
                  value={draft.folder}
                  onChange={(event) => {
                    const folder = event.target.value;
                    follow({ folder, name: slugify(folderName(folder)) ?? '' });
                  }}
                  placeholder="/Users/me/Dev/my-project"
                  required
                />
                <button type="button" onClick={() => void chooseFolder()} disabled={choosing}>
                  Choose folder
                </button>
              </div>
            </div>
            <div className="field">
              <label htmlFor="workspace-name">Name</label>
              <input
                id="workspace-name"
                value={draft.name}
                onChange={(event) => follow({ name: event.target.value })}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="workspace-port">Port</label>
              <input
                id="workspace-port"
                value={draft.port}
                onChange={(event) => follow({ port: event.target.value })}
                placeholder="Leave empty to choose a free one"
                inputMode="numeric"
              />
            </div>
            <div className="field field-check">
              <label>
                <input
                  type="checkbox"
                  checked={draft.network}
                  onChange={(event) => follow({ network: event.target.checked })}
                />
                Other devices on this network can reach it
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={draft.bonjour}
                  onChange={(event) => follow({ bonjour: event.target.checked })}
                />
                Advertise it on this network (experimental)
              </label>
              {bridgeConfigured ? (
                <label>
                  <input
                    type="checkbox"
                    data-testid="workspace-bridge"
                    checked={draft.bridge}
                    onChange={(event) => follow({ bridge: event.target.checked })}
                  />
                  Reachable from anywhere through the bridge
                </label>
              ) : (
                <p className="secondary">
                  To reach this workspace from anywhere, this computer needs a bridge.{' '}
                  <button type="button" className="link" onClick={onSetUpBridge}>
                    Set up a bridge…
                  </button>
                </p>
              )}
            </div>
            <details className="advanced">
              <summary>Advanced</summary>
              <p className="secondary">Leave a name empty to use the workspace's own name.</p>
              <div className="field">
                <label htmlFor="workspace-discovery-name">Name in automatic discovery</label>
                <input
                  id="workspace-discovery-name"
                  value={draft.bonjourServiceName}
                  onChange={(event) => follow({ bonjourServiceName: event.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="workspace-bridge-name">Name at the bridge</label>
                <input
                  id="workspace-bridge-name"
                  value={draft.bridgeDisplayName}
                  onChange={(event) => follow({ bridgeDisplayName: event.target.value })}
                />
              </div>
            </details>
            {error !== null && (
              <p className="notice notice-error" role="alert">
                {error}
              </p>
            )}
            <div className="dialog-actions">
              <button type="button" onClick={onClose}>
                Cancel
              </button>
              <button type="submit" className="primary">
                Install and start
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="secondary" data-testid="installing-target">
              {starting?.folder ?? installing.folder}
            </p>
            <p className="progress" role="status" aria-live="polite">
              <span className="spinner" aria-hidden="true" />
              {starting?.text ?? 'Installing the service…'}
            </p>
            <p className="secondary">
              Preparing plugins can take a long time the first time. You can stop or restart the
              workspace from the list.
            </p>
            <div className="dialog-actions">
              <button type="button" onClick={onClose}>
                Continue in the background
              </button>
            </div>
          </>
        )}
      </form>
    </div>
  );
}
