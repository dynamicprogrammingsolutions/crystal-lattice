import { useCallback, useEffect, useRef, useState } from 'react';
import {
  DEFAULT_HISTORY_RANGE,
  generateIdempotencyKey,
  type AgentBackend,
  type ChatController,
} from '@crystal-lattice/frontend-sdk';
import { useChatController } from '@crystal-lattice/frontend-sdk-react';
import { SlidersHorizontal } from 'lucide-react';

import { Button } from '../../ui/button';
import { Alert, AlertDescription, AlertTitle } from '../../ui/alert';
import { Composer, type ComposerSubmitKind } from '../composer/Composer';
import { MessageList } from '../messages/MessageList';
import {
  DEFAULT_MESSAGE_RANGE,
  isDefaultMessageRange,
  MessageRangeDialog,
  type MessageRangeText,
} from './MessageRangeDialog';

export interface ConversationViewProps {
  backend: AgentBackend;
  sessionId: string;
  title: string;
  /** Called when a request in this session finishes, is cancelled, or fails. */
  onRequestSettled?: () => void;
  /** Which messages the transcript loads. The default is the last fifty. */
  range?: MessageRangeText;
  /** Called when the user applies a range in the Message range dialog. */
  onRangeChange?: (range: MessageRangeText) => void;
}

function describeError(error: unknown): string {
  return error instanceof Error && error.message ? error.message : 'The request failed.';
}

/** The agent of one session, kept with the session and connection it was read from. */
interface AgentLabel {
  backend: AgentBackend;
  sessionId: string;
  agentId: string;
}

/** The submission state of one session. */
interface SubmissionState {
  sessionId: string;
  busy: boolean;
  error: string | null;
}

/**
 * One session: its transcript and composer.
 *
 * Messages are loaded for the session's range, the last fifty by default and
 * again whenever the user applies another range. Then the view follows the
 * session's event stream, as the reference applications do.
 */
export function ConversationView({
  backend,
  sessionId,
  title,
  onRequestSettled,
  range = DEFAULT_MESSAGE_RANGE,
  onRangeChange,
}: ConversationViewProps) {
  const { controller, state } = useChatController({ backend, sessionId, eventsEnabled: true });

  // Values that belong to one session are stored with the session they belong
  // to, so they do not carry over when another session is selected.
  const [agentLabel, setAgentLabel] = useState<AgentLabel | null>(null);
  const [submission, setSubmission] = useState<SubmissionState>({
    sessionId,
    busy: false,
    error: null,
  });
  // The dialog is re-created each time it opens, so it starts from the current range.
  const [rangeDialogId, setRangeDialogId] = useState(0);
  const agentId =
    agentLabel && agentLabel.backend === backend && agentLabel.sessionId === sessionId
      ? agentLabel.agentId
      : null;
  const busy = submission.sessionId === sessionId ? submission.busy : false;
  const submitError = submission.sessionId === sessionId ? submission.error : null;

  useEffect(() => {
    if (!controller) {
      return;
    }
    let cancelled = false;
    const loading = isDefaultMessageRange(range)
      ? loadDefaultRange(controller)
      : applyRangeText(controller, range);
    loading
      .then(() => {
        if (cancelled) {
          return;
        }
        controller.ensureEventStreamingStarted({
          initialSinceId: controller.getSnapshot().eventsCursorId ?? null,
        });
      })
      .catch(() => {
        // Load failures surface through the controller state and the request error.
      });
    return () => {
      cancelled = true;
    };
  }, [controller, range]);

  useEffect(() => {
    let cancelled = false;
    backend
      .getSessionAgent(sessionId)
      .then((next) => {
        if (!cancelled) {
          setAgentLabel({ backend, sessionId, agentId: next });
        }
      })
      .catch(() => {
        // The agent label is optional.
      });
    return () => {
      cancelled = true;
    };
  }, [backend, sessionId]);

  const activeRequestId = state?.activeRequestId ?? null;
  const settledRef = useRef(onRequestSettled);
  const previousActiveRequestIdRef = useRef<string | null | undefined>(undefined);

  useEffect(() => {
    settledRef.current = onRequestSettled;
  }, [onRequestSettled]);

  useEffect(() => {
    const previous = previousActiveRequestIdRef.current;
    if (previous !== undefined && previous !== null && activeRequestId === null) {
      settledRef.current?.();
    }
    previousActiveRequestIdRef.current = activeRequestId;
  }, [activeRequestId]);

  const handleSubmit = useCallback(
    async (kind: ComposerSubmitKind, text: string): Promise<boolean> => {
      if (!controller) {
        return false;
      }
      setSubmission({ sessionId, busy: true, error: null });
      try {
        if (kind === 'send') {
          controller.clearRequestState();
          await controller.sendMessage({
            message: { role: 'user', content: text },
            idempotencyKey: generateIdempotencyKey(),
          });
        } else if (kind === 'append') {
          await controller.appendMessage({ role: 'user', content: text });
        } else {
          controller.clearRequestState();
          await controller.send({ idempotencyKey: generateIdempotencyKey() });
        }
        return true;
      } catch (error) {
        setSubmission({ sessionId, busy: false, error: describeError(error) });
        return false;
      } finally {
        setSubmission((previous) =>
          previous.sessionId === sessionId && previous.busy
            ? { ...previous, busy: false }
            : previous,
        );
      }
    },
    [controller, sessionId],
  );

  const handleCancelRequest = useCallback(async () => {
    if (!controller) {
      return;
    }
    setSubmission({ sessionId, busy: true, error: null });
    try {
      await controller.cancelActiveRequest();
    } catch (error) {
      setSubmission({ sessionId, busy: false, error: describeError(error) });
    } finally {
      setSubmission((previous) =>
        previous.sessionId === sessionId && previous.busy ? { ...previous, busy: false } : previous,
      );
    }
  }, [controller, sessionId]);

  const requestError = state?.requestError?.detail ?? null;

  return (
    <section
      data-testid="conversation-view"
      aria-label="Conversation"
      className="flex min-h-0 flex-1 flex-col"
    >
      <header className="flex min-w-0 items-center justify-between gap-3 border-b border-(--cl-border) px-4 py-2">
        <div className="min-w-0">
          <h1 data-testid="conversation-title" className="truncate text-cl-large font-semibold">
            {title}
          </h1>
          <p className="truncate text-cl-tiny text-(--cl-text-secondary)">
            {agentId && agentId !== 'default' ? `Agent: ${agentId} · ` : ''}
            {sessionId}
          </p>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Message limit"
          data-testid="conversation-message-limit"
          onClick={() => setRangeDialogId((id) => id + 1)}
        >
          <SlidersHorizontal />
        </Button>
      </header>

      <MessageList
        messages={state?.messages ?? []}
        streamingRow={state?.streamingRow ?? null}
        loading={state?.loading ?? false}
        requestActive={activeRequestId !== null}
        resetKey={sessionId}
      />

      {(requestError || submitError) && (
        <div className="flex flex-col gap-2 px-4 pb-2">
          {requestError && (
            <Alert variant="destructive" data-testid="request-error">
              <AlertTitle>Request failed</AlertTitle>
              <AlertDescription>{requestError}</AlertDescription>
            </Alert>
          )}
          {submitError && (
            <Alert variant="destructive" data-testid="submit-error">
              <AlertTitle>Could not submit</AlertTitle>
              <AlertDescription>{submitError}</AlertDescription>
            </Alert>
          )}
        </div>
      )}

      <div className="border-t border-(--cl-border) p-3">
        <Composer
          disabled={false}
          requestActive={activeRequestId !== null}
          busy={busy}
          onSubmit={handleSubmit}
          onCancelRequest={handleCancelRequest}
        />
      </div>

      <MessageRangeDialog
        key={rangeDialogId}
        open={rangeDialogId > 0}
        range={range}
        onCancel={() => setRangeDialogId(0)}
        onApply={(next) => {
          setRangeDialogId(0);
          onRangeChange?.(next);
        }}
      />
    </section>
  );
}

/** Loads the shared default range: the last fifty messages. */
function loadDefaultRange(controller: ChatController): Promise<void> {
  controller.setHistoryRange(DEFAULT_HISTORY_RANGE);
  return controller.loadMessages();
}

/** Sets a range typed by the user and loads it. */
function applyRangeText(controller: ChatController, range: MessageRangeText): Promise<void> {
  controller.setHistoryRangeFromRangeText({ startText: range.startText, endText: range.endText });
  return controller.loadMessagesFromRangeText({
    startText: range.startText,
    endText: range.endText,
  });
}

/** What the conversation area shows when no session is selected. */
export function ConversationPlaceholder({
  connected,
  onNewSession,
}: {
  connected: boolean;
  onNewSession: () => void;
}) {
  return (
    <div
      data-testid="conversation-placeholder"
      className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center"
    >
      {!connected ? (
        <p className="text-cl-normal text-(--cl-text-secondary)">
          Connect to a server, then pick a session.
        </p>
      ) : (
        <>
          <p className="text-cl-normal text-(--cl-text-secondary)">
            Pick a session, or start a new one.
          </p>
          <Button type="button" data-testid="conversation-new-session" onClick={onNewSession}>
            New session
          </Button>
        </>
      )}
    </div>
  );
}
