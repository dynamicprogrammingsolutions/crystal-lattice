import { useEffect, useState } from 'react';

import { api, LOG_LEVELS, type LogSource, type Workspace, type WorkspaceAction } from '../api';

const LINES = 200;

interface Props {
  workspace: Workspace;
  /** Changes whenever the workspaces were listed again. */
  revision: number;
  /** Sets the log level; the application says when it applies. */
  onLogLevel: (name: string, level: string | null) => Promise<string | undefined>;
  /** Runs an action on the workspace, such as a restart. */
  onAction: (name: string, action: WorkspaceAction) => void;
  onClose: () => void;
}

/**
 * The logs of one workspace: the service log, which is what a person at a
 * terminal would have seen, and the application log, which is what diagnosis
 * needs. Each follows the log while the view is open. The workspace's log
 * level is chosen here, since this is where it matters.
 */
export function LogView({ workspace, revision, onLogLevel, onAction, onClose }: Props) {
  const [source, setSource] = useState<LogSource>('service');
  // A workspace that cannot write an application log is not offered one:
  // the choice falls back to the service log.
  const hasApplicationLog = workspace.applicationLogFile !== null;
  const shownSource: LogSource =
    source === 'application' && !hasApplicationLog ? 'service' : source;
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [levelBusy, setLevelBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api
      .readLog(workspace.name, LINES, shownSource)
      .then((log) => {
        if (current) {
          setText(log);
          setError(null);
        }
      })
      .catch((reason: unknown) => {
        if (current) {
          setError(String(reason));
          setText('');
        }
      });
    return () => {
      current = false;
    };
  }, [workspace.name, shownSource, revision]);

  const changeLevel = async (level: string | null) => {
    setLevelBusy(true);
    setNote(null);
    try {
      setNote((await onLogLevel(workspace.name, level)) ?? null);
    } catch (reason) {
      setError(String(reason));
    } finally {
      setLevelBusy(false);
    }
  };

  return (
    <section className="log" aria-labelledby="log-title">
      <header className="log-header">
        <h2 id="log-title">Logs of {workspace.name}</h2>
        <div className="log-controls">
          <div className="segmented" role="group" aria-label="Which log">
            <button
              type="button"
              aria-pressed={shownSource === 'service'}
              onClick={() => setSource('service')}
            >
              Service log
            </button>
            <button
              type="button"
              aria-pressed={shownSource === 'application'}
              disabled={!hasApplicationLog}
              title={
                hasApplicationLog
                  ? undefined
                  : 'This workspace starts its server without an application log.'
              }
              onClick={() => setSource('application')}
            >
              Application log
            </button>
          </div>
          <label className="level">
            Log level{' '}
            <select
              aria-label="Log level"
              value={workspace.logLevel ?? ''}
              disabled={levelBusy}
              onChange={(event) => void changeLevel(event.target.value || null)}
            >
              <option value="">Default</option>
              {LOG_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </label>
          <span className="secondary">Applies after a restart</span>
          <button
            type="button"
            disabled={!workspace.actions.includes('restart')}
            onClick={() => onAction(workspace.name, 'restart')}
          >
            Restart
          </button>
        </div>
        <div className="dialog-actions">
          <button type="button" onClick={() => void api.revealLogFile(workspace.name, shownSource)}>
            Open log file
          </button>
          <button type="button" className="primary" onClick={onClose}>
            Back
          </button>
        </div>
      </header>
      {note !== null && (
        <p className="notice notice-info" role="status">
          {note}
        </p>
      )}
      {error !== null && (
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      )}
      <pre className="log-text">
        {text === '' ? (error === null ? 'Reading the log…' : '') : text}
      </pre>
    </section>
  );
}
