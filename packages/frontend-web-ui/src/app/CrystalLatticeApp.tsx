import { useCallback, useEffect, useState } from 'react';
import type { AgentBackend, SessionSummary } from '@crystal-lattice/frontend-sdk';
import { useAgentsController, useSessionsController } from '@crystal-lattice/frontend-sdk-react';

import { ThemeProvider } from '../theme/ThemeContext';
import type { PlatformAdapters } from '../platform/platformAdapters';
import { ConnectionView } from './connection/ConnectionView';
import { useConnection, type ConnectionAddress } from './connection/useConnection';
import { ConversationPlaceholder, ConversationView } from './conversation/ConversationView';
import type { MessageRangeText } from './conversation/MessageRangeDialog';
import { PlusIcon } from 'lucide-react';

import { ConnectionIndicator } from './connection/ConnectionIndicator';
import { Button } from '../ui/button';
import { DesktopLayout } from './layout/DesktopLayout';
import type { LayoutComponent } from './layout/types';
import { AgentPickerDialog } from './sessions/AgentPickerDialog';
import { SessionsView } from './sessions/SessionsView';

export interface CrystalLatticeAppProps {
  /** The host's storage, link opening, and direct-backend capabilities. */
  adapters: PlatformAdapters;
  /** How the views are arranged. A host selects the layout for its window; the default suits a desktop window. */
  layout?: LayoutComponent;
  /** The address the connect form starts with; the shared default matches the mobile application. */
  defaultAddress?: ConnectionAddress;
}

/** Which session is selected, tied to the connection it belongs to. */
interface SessionSelection {
  backend: AgentBackend;
  sessionId: string;
}

/**
 * The Crystal Lattice application shell: connection, sessions, and one
 * conversation. It is built once; a host supplies platform adapters and a
 * layout and mounts it unchanged.
 */
export function CrystalLatticeApp({
  adapters,
  layout: Layout = DesktopLayout,
  defaultAddress,
}: CrystalLatticeAppProps) {
  const connection = useConnection(adapters);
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
  const handleNewSession = useCallback(() => {
    const agents = agentsState?.agents ?? [];
    if (agents.length > 1) {
      setAgentPickerOpen(true);
      return;
    }
    void createSession(agents[0]);
  }, [agentsState, createSession]);

  return (
    <ThemeProvider>
      <Layout
        connection={<ConnectionView connection={connection} defaultAddress={defaultAddress} />}
        sessions={
          <SessionsView
            state={sessionsState}
            connected={backend !== null}
            creating={creatingSession}
            actionError={sessionActionError}
            selectedSessionId={selectedSessionId}
            onSelect={(sessionId) => backend && setSelection({ backend, sessionId })}
            onRefresh={loadSessions}
            onNewSession={() => void handleNewSession()}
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
            onClick={() => void handleNewSession()}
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
              onNewSession={() => void handleNewSession()}
            />
          )
        }
      />

      <AgentPickerDialog
        agents={agentsState?.descriptors ?? []}
        open={agentPickerOpen}
        onCancel={() => setAgentPickerOpen(false)}
        onChoose={(agentId) => {
          setAgentPickerOpen(false);
          void createSession(agentId);
        }}
      />
    </ThemeProvider>
  );
}

function sessionTitle(sessions: readonly SessionSummary[], sessionId: string): string {
  return (
    sessions.find((session) => session.session_id === sessionId)?.presentation?.title ||
    'New session'
  );
}
