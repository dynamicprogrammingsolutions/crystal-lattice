import type { Workspace, WorkspaceAction } from '../api';
import { actionLabel } from '../words';

interface Props {
  workspaces: Workspace[];
  /** `<workspace>:<action>` while an operation runs, or null. */
  busy: string | null;
  onAction: (name: string, action: WorkspaceAction) => void;
}

/**
 * The workspaces with their state, their address, and what the user can do
 * with each. Removing is always offered; the application asks before it.
 */
export function WorkspaceTable({ workspaces, busy, onAction }: Props) {
  if (workspaces.length === 0) {
    return (
      <p className="empty" data-testid="no-workspaces">
        No workspaces yet. Add one to run its server as a service that starts when you sign in.
      </p>
    );
  }
  return (
    <table className="workspaces">
      <thead>
        <tr>
          <th scope="col">Workspace</th>
          <th scope="col">State</th>
          <th scope="col">Address</th>
          <th scope="col">
            <span className="visually-hidden">Actions</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {workspaces.map((workspace) => {
          const actions = workspace.actions.includes('remove')
            ? workspace.actions
            : [...workspace.actions, 'remove' as WorkspaceAction];
          return (
            <tr key={workspace.name} data-testid={`workspace-${workspace.name}`}>
              <td>
                <strong>{workspace.name}</strong>
                <span className="secondary" title={workspace.folder}>
                  {workspace.folder}
                </span>
              </td>
              <td>
                <span className={`state state-${workspace.state}`}>{workspace.text}</span>
              </td>
              <td className="secondary">{workspace.address ?? ''}</td>
              <td className="actions">
                {actions.map((action) => (
                  <button
                    key={action}
                    type="button"
                    disabled={busy !== null}
                    onClick={() => onAction(workspace.name, action)}
                  >
                    {actionLabel(action)}
                  </button>
                ))}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
