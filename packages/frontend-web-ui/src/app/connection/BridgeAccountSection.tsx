import { LogOutIcon, RefreshCwIcon } from 'lucide-react';

import { Alert, AlertDescription } from '../../ui/alert';
import { Badge } from '../../ui/badge';
import { Button } from '../../ui/button';
import { Spinner } from '../../ui/spinner';
import { bridgeServerName, type ActiveConnection } from './useConnection';
import { useBridgeAccountState } from './useBridgeAccount';
import type { BridgeAccount } from './bridgeAccount';
import type { BridgeServer } from '@crystal-lattice/frontend-sdk';

export interface BridgeAccountSectionProps {
  account: BridgeAccount;
  /** The connection in place, to mark its server in the list. */
  activeConnection: ActiveConnection | null;
  connecting: boolean;
  /** Connects to a server of the account through the bridge. */
  onConnect: (server: BridgeServer) => void;
  /** Stops the attempt under way. */
  onStop: () => void;
}

/**
 * The account of the bridge: whether somebody is signed in, the way in and
 * out, and the servers the account reaches.
 */
export function BridgeAccountSection({
  account,
  activeConnection,
  connecting,
  onConnect,
  onStop,
}: BridgeAccountSectionProps) {
  const state = useBridgeAccountState(account);
  const { status, busy, error, servers } = state;
  const checking = busy && status === 'unknown';
  const activeServerId =
    activeConnection?.kind === 'bridge' ? activeConnection.serverId : undefined;

  return (
    <div className="flex flex-col gap-1" aria-label="Bridge account">
      <div className="flex items-center justify-between gap-2">
        <span className="text-cl-tiny tracking-wide text-(--cl-text-muted) uppercase">Account</span>
        <Badge
          data-testid="bridge-account-status"
          data-state={status}
          variant={
            status === 'signed_in'
              ? 'secondary'
              : status === 'unavailable'
                ? 'destructive'
                : 'outline'
          }
        >
          {status === 'signed_in'
            ? 'Signed in'
            : status === 'unavailable'
              ? 'Unavailable'
              : checking
                ? 'Checking…'
                : 'Not signed in'}
        </Badge>
      </div>

      {status === 'signed_out' && (
        <Button
          type="button"
          data-testid="bridge-sign-in"
          disabled={busy}
          onClick={() => void account.signIn()}
        >
          Sign in
        </Button>
      )}

      {status === 'signed_in' && (
        <div className="flex items-center justify-between gap-2">
          <span
            data-testid="bridge-account-name"
            className="min-w-0 truncate text-cl-normal text-(--cl-text)"
            title={state.name ?? undefined}
          >
            {state.name ?? 'Your account'}
          </span>
          <div className="flex items-center gap-1">
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              data-testid="bridge-account-refresh"
              aria-label="Refresh the servers"
              title="Refresh the servers"
              disabled={busy}
              onClick={() => void account.check()}
            >
              <RefreshCwIcon className="size-3.5" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              data-testid="bridge-sign-out"
              aria-label="Sign out"
              title="Sign out"
              disabled={busy}
              onClick={() => void account.signOut()}
            >
              <LogOutIcon />
            </Button>
          </div>
        </div>
      )}

      {status === 'unavailable' && (
        <Button
          type="button"
          variant="outline"
          data-testid="bridge-account-retry"
          disabled={busy}
          onClick={() => void account.check()}
        >
          Try again
        </Button>
      )}

      {error && (
        <Alert variant="destructive" data-testid="bridge-account-error">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {status === 'signed_in' && (
        <div className="flex flex-col gap-1" aria-label="Your servers">
          <span className="mt-1 text-cl-tiny tracking-wide text-(--cl-text-muted) uppercase">
            Your servers
          </span>
          {servers.length === 0 && (
            <span
              data-testid="bridge-servers-empty"
              className="text-cl-small text-(--cl-text-secondary)"
            >
              No server is connected to your bridge.
            </span>
          )}
          {servers.map((server) => {
            const name = bridgeServerName(server);
            const detail = [
              server.computer_name !== name ? server.computer_name : null,
              server.location ?? null,
            ]
              .filter((part): part is string => Boolean(part))
              .join(' · ');
            return (
              <button
                type="button"
                key={server.server_id}
                data-testid={`bridge-server-${server.server_id}`}
                aria-pressed={activeServerId === server.server_id}
                className="min-w-0 truncate rounded text-left text-cl-normal text-(--cl-text) hover:underline disabled:opacity-50 aria-pressed:font-semibold"
                title={detail || name}
                disabled={connecting}
                onClick={() => onConnect(server)}
              >
                {name}
              </button>
            );
          })}
          {connecting && (
            <div className="flex items-center gap-2">
              <span
                data-testid="bridge-connecting"
                className="flex items-center gap-1 text-cl-small text-(--cl-text-secondary)"
              >
                <Spinner className="size-3" />
                Connecting…
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                data-testid="bridge-stop"
                onClick={onStop}
              >
                Stop
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
