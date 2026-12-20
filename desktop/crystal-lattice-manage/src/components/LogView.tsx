import { useEffect, useState } from 'react';

import { api, type Workspace } from '../api';

const LINES = 200;

interface Props {
  workspace: Workspace;
  /** Changes whenever the workspaces were listed again. */
  revision: number;
  onClose: () => void;
}

/** The last lines of a workspace's service log, following it while open. */
export function LogView({ workspace, revision, onClose }: Props) {
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api
      .readLog(workspace.name, LINES)
      .then((log) => {
        if (current) {
          setText(log);
          setError(null);
        }
      })
      .catch((reason: unknown) => {
        if (current) {
          setError(String(reason));
        }
      });
    return () => {
      current = false;
    };
  }, [workspace.name, revision]);

  return (
    <section className="log" aria-labelledby="log-title">
      <header className="log-header">
        <h2 id="log-title">Log of {workspace.name}</h2>
        <div className="dialog-actions">
          <button type="button" onClick={() => void api.revealLogFile(workspace.name)}>
            Open log file
          </button>
          <button type="button" className="primary" onClick={onClose}>
            Back
          </button>
        </div>
      </header>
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
