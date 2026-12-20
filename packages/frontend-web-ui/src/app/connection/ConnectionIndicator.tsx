import { cn } from '../../ui/cn';

import type { useConnection } from './useConnection';

type ConnectionState = ReturnType<typeof useConnection>;

/**
 * A compact status of the connection, for a layout that keeps an action bar
 * instead of showing the connection view all the time.
 */
export function ConnectionIndicator({ connection }: { connection: ConnectionState }) {
  const state = connection.activeConnection
    ? 'connected'
    : connection.connecting
      ? 'connecting'
      : 'disconnected';
  const label =
    state === 'connected' ? 'Connected' : state === 'connecting' ? 'Connecting' : 'Not connected';

  return (
    <span
      data-testid="connection-indicator"
      data-state={state}
      className="inline-flex min-w-0 items-center gap-1.5"
    >
      <span
        aria-hidden="true"
        className={cn(
          'size-2 shrink-0 rounded-full',
          state === 'connected' && 'bg-(--cl-success)',
          state === 'connecting' && 'bg-(--cl-warning)',
          state === 'disconnected' && 'bg-(--cl-text-muted)',
        )}
      />
      <span className="truncate">{label}</span>
    </span>
  );
}
