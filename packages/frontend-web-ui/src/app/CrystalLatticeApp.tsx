import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react';
import type { AgentBackend, SessionSummary } from '@crystal-lattice/frontend-sdk';
import { useAgentsController, useSessionsController } from '@crystal-lattice/frontend-sdk-react';

import { ThemeProvider } from '../theme/ThemeContext';
import type { PlatformAdapters } from '../platform/platformAdapters';
import { ConnectionView } from './connection/ConnectionView';
import { useConnection, type ConnectionAddress } from './connection/useConnection';
import { ConversationPlaceholder, ConversationView } from './conversation/ConversationView';
import type { MessageRangeText } from './conversation/MessageRangePopover';
import { PlusIcon } from 'lucide-react';

import { ConnectionIndicator } from './connection/ConnectionIndicator';
import { Button } from '../ui/button';
import { defaultUiComponents, UiComponentsProvider, type UiComponents } from './UiComponents';
import { AgentPickerPopover } from './sessions/AgentPickerPopover';
import { SessionsView } from './sessions/SessionsView';

export interface CrystalLatticeAppProps {
  /** What the UI needs from its host: storage, and the way to a server. */
  adapters: PlatformAdapters;
  /** The components to replace, by name. The rest are the shared ones. */
  components?: Partial<UiComponents>;
  /** The address the connect form starts with; the shared default matches the mobile application. */
  defaultAddress?: ConnectionAddress;
  /**
   * A line under a failed connection's reason, for a page whose way to a
   * server is not the obvious one: the development page reaches a server
   * through its own proxy.
   */
  connectionHint?: string;
  /**
   * The address of a server the host already knows, to connect to by itself:
   * once, when it is first given. After a disconnect nothing connects again
   * on its own.
   */
  autoConnectAddress?: ConnectionAddress;
  /**
   * The address the sign-in provider returned to, when the page loaded on
   * it: the sign-in is finished once, and its outcome is the account's.
   */
  bridgeReturn?: string;
}

/** Which session is selected, tied to the connection it belongs to. */
interface SessionSelection {
  backend: AgentBackend;
  sessionId: string;
}

/**
 * The Crystal Lattice application shell: connection, sessions, and one
 * conversation. It is built once; a host supplies platform adapters and the
 * components it replaces, and mounts it unchanged.
 */
export function CrystalLatticeApp({
  adapters,
  components,
  defaultAddress,
  connectionHint,
  autoConnectAddress,
  bridgeReturn,
}: CrystalLatticeAppProps) {
  const connection = useConnection(adapters, { autoConnectAddress });

  // A return is finished once: a second effect for the same address, as the
  // development mode runs, must not offer the same return twice.
  const returned = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (bridgeReturn === undefined || returned.current === bridgeReturn || !connection.bridge) {
      return;
    }
    returned.current = bridgeReturn;
    void connection.bridge.completeSignIn(bridgeReturn);
  }, [bridgeReturn, connection.bridge]);
  const ui = useMemo(() => ({ ...defaultUiComponents, ...components }), [components]);
  const backend = connection.backend;

  const { controller: sessionsController, state: sessionsState } = useSessionsController({
    backend,
  });

  // The agents of the connected server, for choosing the agent of a new
  // session. The SDK caches agents by key, so the key names the connection:
  // another server must not be offered this server's agents.
  const { state: agentsState } = useAgentsController({
    backend,
    cacheKey: `crystal-lattice-web-ui:${connection.activeConnection?.id ?? 'disconnected'}`,
  });
  const [agentPickerOpen, setAgentPickerOpen] = useState(false);
  // The control that asked for the choice of an agent, which the popover opens next to.
  const [agentPickerAnchor, setAgentPickerAnchor] = useState<HTMLElement | null>(null);

  // The message range of each session, kept for as long as the UI runs.
  const [ranges, setRanges] = useState<Record<string, MessageRangeText>>({});

  // Session ids belong to one server, so a selection made on another connection is ignored.
  const [selection, setSelection] = useState<SessionSelection | null>(null);
  const selectedSessionId = selection && selection.backend === backend ? selection.sessionId : null;
  const [creatingSession, setCreatingSession] = useState(false);
  const [sessionActionError, setSessionActionError] = useState<string | null>(null);

  const loadSessions = useCallback(() => {
    sessionsController?.load({ force: true }).catch(() => {
      // The sessions controller reports load errors in its state.
    });
  }, [sessionsController]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const createSession = useCallback(
    async (agentId?: string) => {
      if (!sessionsController) {
        return;
      }
      setCreatingSession(true);
      setSessionActionError(null);
      try {
        const { sessionId } = await sessionsController.createSession(
          agentId ? { agentId } : undefined,
        );
        if (backend) {
          setSelection({ backend, sessionId });
        }
        loadSessions();
      } catch (error) {
        setSessionActionError(
          error instanceof Error && error.message ? error.message : 'Could not create the session.',
        );
      } finally {
        setCreatingSession(false);
      }
    },
    [backend, loadSessions, sessionsController],
  );

  // As in the reference applications, the agent is chosen for a new session.
  // This UI asks only when the server offers more than one.
  // The control that is pressed is remembered, so that the choice opens next to it.
  const handleNewSession = useCallback(
    (event?: MouseEvent<HTMLButtonElement>) => {
      const agents = agentsState?.agents ?? [];
      if (agents.length > 1) {
        setAgentPickerAnchor(event?.currentTarget ?? null);
        setAgentPickerOpen(true);
        return;
      }
      void createSession(agents[0]);
    },
    [agentsState, createSession],
  );

  return (
    <ThemeProvider>
      <UiComponentsProvider value={ui}>
        <ui.Layout
          connection={
            <ConnectionView
              connection={connection}
              defaultAddress={defaultAddress}
              connectionHint={connectionHint}
            />
          }
          sessions={
            <SessionsView
              state={sessionsState}
              connected={backend !== null}
              creating={creatingSession}
              actionError={sessionActionError}
              selectedSessionId={selectedSessionId}
              onSelect={(sessionId) => backend && setSelection({ backend, sessionId })}
              onRefresh={loadSessions}
              onNewSession={handleNewSession}
            />
          }
          connectionStatus={<ConnectionIndicator connection={connection} />}
          newSessionAction={
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="New session"
              data-testid="new-session-action"
              onClick={(event) => handleNewSession(event)}
            >
              <PlusIcon />
            </Button>
          }
          conversation={
            backend && selectedSessionId ? (
              <ConversationView
                backend={backend}
                sessionId={selectedSessionId}
                title={sessionTitle(sessionsState?.sessions ?? [], selectedSessionId)}
                onRequestSettled={loadSessions}
                range={ranges[selectedSessionId]}
                onRangeChange={(range) =>
                  setRanges((previous) => ({ ...previous, [selectedSessionId]: range }))
                }
              />
            ) : (
              <ConversationPlaceholder
                connected={backend !== null}
                onNewSession={handleNewSession}
              />
            )
          }
        />

        <AgentPickerPopover
          agents={agentsState?.descriptors ?? []}
          open={agentPickerOpen}
          anchor={agentPickerAnchor}
          onOpenChange={(next) => {
            setAgentPickerOpen(next);
            if (!next) {
              setAgentPickerAnchor(null);
            }
          }}
          onChoose={(agentId) => {
            setAgentPickerOpen(false);
            setAgentPickerAnchor(null);
            void createSession(agentId);
          }}
        />
      </UiComponentsProvider>
    </ThemeProvider>
  );
}

function sessionTitle(sessions: readonly SessionSummary[], sessionId: string): string {
  return (
    sessions.find((session) => session.session_id === sessionId)?.presentation?.title ||
    'New session'
  );
}
