import { useState, type FormEvent } from 'react';
import { ChevronRight, Trash2Icon, UnplugIcon } from 'lucide-react';
import { cn } from '../../ui/cn';

import { Alert, AlertDescription } from '../../ui/alert';
import { Badge } from '../../ui/badge';
import { Button } from '../../ui/button';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '../../ui/collapsible';
import { Input } from '../../ui/input';
import { Spinner } from '../../ui/spinner';
import {
  DEFAULT_HOST,
  DEFAULT_PORT,
  type ConnectionAddress,
  type UseConnectionResult,
} from './useConnection';
import { BridgeAccountSection } from './BridgeAccountSection';

export interface ConnectionViewProps {
  connection: UseConnectionResult;
  /** The address the form starts with. */
  defaultAddress?: ConnectionAddress;
  /** A line under the reason of a failed connection: how this page reaches a server, when that is not obvious. */
  connectionHint?: string;
}

/**
 * Connection status, the account of the bridge with its servers, the connect
 * form, and saved direct connections: each only when the host offers it.
 */
export function ConnectionView({
  connection,
  defaultAddress,
  connectionHint,
}: ConnectionViewProps) {
  const { activeConnection, connections, connecting, error } = connection;
  const offersDirect = connection.connectionTypes.includes('direct');
  const account = connection.connectionTypes.includes('bridge') ? connection.bridge : null;
  const [host, setHost] = useState(defaultAddress?.host ?? DEFAULT_HOST);
  const [port, setPort] = useState(defaultAddress?.port ?? DEFAULT_PORT);
  const [formOpen, setFormOpen] = useState(!activeConnection);

  const connect = () => {
    void connection.connectAddress(host, Number.parseInt(port, 10));
  };

  // Enter in a field submits the form; the button connects directly.
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    connect();
  };

  const saved = connections.filter((entry) => entry.id !== activeConnection?.id);

  return (
    <section
      data-testid="connection-view"
      aria-label="Connection"
      className="flex flex-col gap-2 p-3"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-cl-title font-semibold">Crystal Lattice</span>
        <Badge data-testid="connection-status" variant={activeConnection ? 'secondary' : 'outline'}>
          {activeConnection ? 'Connected' : 'Not connected'}
        </Badge>
      </div>

      {activeConnection && (
        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            data-testid={`connection-active-${activeConnection.id}`}
            className="min-w-0 truncate text-left text-cl-normal text-(--cl-text) hover:underline"
            title={activeConnection.name}
          >
            {activeConnection.name}
          </button>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            data-testid="connection-disconnect"
            aria-label="Disconnect"
            onClick={connection.disconnect}
          >
            <UnplugIcon />
          </Button>
        </div>
      )}

      {account && (
        <>
          {!offersDirect && (
            <span data-testid="connection-how" className="text-cl-small text-(--cl-text-secondary)">
              Reaches your servers through your bridge account.
            </span>
          )}
          <BridgeAccountSection
            account={account}
            activeConnection={activeConnection}
            connecting={connecting}
            onConnect={(server) => void connection.connectBridge(server)}
            onStop={connection.cancelConnecting}
          />
        </>
      )}

      {offersDirect && (
        <Collapsible open={formOpen} onOpenChange={setFormOpen} data-testid="connection-form">
          <CollapsibleTrigger
            data-testid="connection-form-toggle"
            className="flex w-full items-center gap-1 rounded text-left text-cl-small text-(--cl-text-secondary) hover:text-(--cl-text) focus-visible:outline-2 focus-visible:outline-(--cl-ring)"
          >
            <ChevronRight
              aria-hidden
              className={cn('size-3.5 transition-transform', formOpen && 'rotate-90')}
            />
            <span>Connect to a server</span>
          </CollapsibleTrigger>
          <CollapsibleContent>
            <form onSubmit={submit} className="mt-2 flex flex-col gap-2">
              <label className="flex flex-col gap-1 text-cl-small text-(--cl-text-secondary)">
                <span>Server host</span>
                <Input
                  className="bg-(--cl-surface)"
                  data-testid="connection-host"
                  value={host}
                  onChange={(event) => setHost(event.target.value)}
                  autoComplete="off"
                  spellCheck={false}
                />
              </label>
              <label className="flex flex-col gap-1 text-cl-small text-(--cl-text-secondary)">
                <span>Server port</span>
                <Input
                  className="bg-(--cl-surface)"
                  data-testid="connection-port"
                  inputMode="numeric"
                  value={port}
                  onChange={(event) => setPort(event.target.value)}
                  autoComplete="off"
                />
              </label>
              <Button
                type="button"
                data-testid="connection-connect"
                disabled={connecting}
                onClick={connect}
              >
                {connecting ? (
                  <>
                    <Spinner className="size-3" />
                    Connecting…
                  </>
                ) : (
                  'Connect'
                )}
              </Button>
              {connecting && (
                <Button
                  type="button"
                  variant="outline"
                  data-testid="connection-stop"
                  onClick={connection.cancelConnecting}
                >
                  Stop
                </Button>
              )}
            </form>
          </CollapsibleContent>
        </Collapsible>
      )}

      {error && (
        <Alert variant="destructive" data-testid="connection-error">
          <AlertDescription>
            {error}
            {connectionHint ? <span className="mt-1 block">{connectionHint}</span> : null}
          </AlertDescription>
        </Alert>
      )}

      {offersDirect && saved.length > 0 && (
        <div className="flex flex-col gap-1" aria-label="Saved connections">
          <span className="text-cl-tiny tracking-wide text-(--cl-text-muted) uppercase">Saved</span>
          {saved.map((entry) => (
            <div key={entry.id} className="flex items-center justify-between gap-1">
              <button
                type="button"
                data-testid={`connection-saved-${entry.id}`}
                className="min-w-0 truncate rounded text-left text-cl-normal text-(--cl-text) hover:underline disabled:opacity-50"
                title={entry.name}
                disabled={connecting}
                onClick={() => void connection.connectSaved(entry)}
              >
                {entry.name}
              </button>
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                data-testid={`connection-remove-${entry.id}`}
                aria-label={`Remove ${entry.name}`}
                onClick={() => void connection.removeConnection(entry.id)}
              >
                <Trash2Icon />
              </Button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
