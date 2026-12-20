import type { SessionSummary, SessionsControllerState } from '@crystal-lattice/frontend-sdk';
import { PlusIcon, RefreshCwIcon } from 'lucide-react';
import { cn } from '../../ui/cn';

import { Button } from '../../ui/button';
import { Spinner } from '../../ui/spinner';

export interface SessionsViewProps {
  state: SessionsControllerState | null;
  /** Whether a server connection is active. */
  connected: boolean;
  /** Whether a new session is being created. */
  creating: boolean;
  /** Why the last session action failed, if it did. */
  actionError?: string | null;
  selectedSessionId: string | null;
  onSelect: (sessionId: string) => void;
  onRefresh: () => void;
  onNewSession: () => void;
}

const timeOfDay = new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit' });
const dayOfMonth = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' });

/** The time of day for sessions modified today, otherwise the date. */
export function formatSessionTime(modifiedSeconds: number, now: Date = new Date()): string {
  if (!Number.isFinite(modifiedSeconds)) {
    return '';
  }
  const date = new Date(modifiedSeconds * 1000);
  if (Number.isNaN(date.getTime())) {
    return '';
  }
  return date.toDateString() === now.toDateString()
    ? timeOfDay.format(date)
    : dayOfMonth.format(date);
}

/** The session list of the active connection. */
export function SessionsView({
  state,
  connected,
  creating,
  actionError,
  selectedSessionId,
  onSelect,
  onRefresh,
  onNewSession,
}: SessionsViewProps) {
  const sessions = state?.sessions ?? [];
  const loading = state?.loading ?? false;

  return (
    <section
      data-testid="sessions-view"
      aria-label="Sessions"
      className="flex min-h-0 flex-1 flex-col"
    >
      <header className="flex items-center justify-between gap-2 px-3 py-2">
        <h2 className="text-cl-normal font-semibold">Sessions</h2>
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            data-testid="sessions-refresh"
            aria-label="Refresh sessions"
            disabled={!connected || loading}
            onClick={onRefresh}
          >
            {loading ? <Spinner /> : <RefreshCwIcon />}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            data-testid="sessions-new"
            aria-label="New session"
            disabled={!connected || creating}
            onClick={onNewSession}
          >
            {creating ? <Spinner /> : <PlusIcon />}
          </Button>
        </div>
      </header>

      {actionError && (
        <p
          data-testid="session-action-error"
          role="alert"
          className="px-3 text-cl-small text-(--cl-danger)"
        >
          {actionError}
        </p>
      )}

      {!connected ? (
        <p
          data-testid="sessions-disconnected"
          className="px-3 text-cl-small text-(--cl-text-muted)"
        >
          Connect to a server to see its sessions.
        </p>
      ) : state?.error ? (
        <p
          data-testid="sessions-error"
          role="alert"
          className="px-3 text-cl-small text-(--cl-danger)"
        >
          {state.error}
        </p>
      ) : sessions.length === 0 ? (
        <p data-testid="sessions-empty" className="px-3 text-cl-small text-(--cl-text-muted)">
          {loading ? 'Loading sessions…' : 'No sessions yet. Create one to start.'}
        </p>
      ) : null}

      {sessions.length > 0 && (
        <ul className="m-0 flex min-h-0 flex-1 list-none flex-col gap-0.5 overflow-y-auto px-2 pb-2">
          {sessions.map((session: SessionSummary) => {
            const selected = session.session_id === selectedSessionId;
            return (
              <li key={session.session_id}>
                <button
                  type="button"
                  data-testid={`session-row-${session.session_id}`}
                  data-session-id={session.session_id}
                  aria-current={selected ? 'true' : undefined}
                  className={cn(
                    'flex w-full flex-col items-stretch rounded-md px-(--cl-box-padding) py-1.5 text-left hover:bg-(--cl-surface-alt) focus-visible:outline-2 focus-visible:outline-(--cl-ring)',
                    selected && 'bg-(--cl-primary-muted)',
                  )}
                  onClick={() => onSelect(session.session_id)}
                >
                  <span className="truncate text-cl-normal text-(--cl-text)">
                    {session.presentation?.title || session.session_id}
                  </span>
                  <span className="flex gap-2 text-cl-tiny text-(--cl-text-secondary)">
                    <span className="min-w-0 flex-1 truncate">{session.preview}</span>
                    <time className="shrink-0">{formatSessionTime(session.modified)}</time>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
