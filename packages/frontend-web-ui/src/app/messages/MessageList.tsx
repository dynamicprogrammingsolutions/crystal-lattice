import type { IndexedMessage, StreamingRow } from '@crystal-lattice/frontend-sdk';
import { ArrowDownIcon } from 'lucide-react';

import { Button } from '../../ui/button';
import { Spinner } from '../../ui/spinner';
import { MessageBubble } from './MessageBubble';
import { useFollowTail } from '../transcript/useFollowTail';

export interface MessageListProps {
  messages: readonly IndexedMessage[];
  /** The in-progress assistant row, when a request is streaming. */
  streamingRow: StreamingRow | null;
  /** Whether messages are being (re)loaded. */
  loading: boolean;
  /** Whether a request is running in the session. */
  requestActive: boolean;
  /** Identifies the transcript, so a new one starts at the bottom. */
  resetKey: string | null;
}

/**
 * The transcript: messages in order, then the streaming row, then the
 * request indicator. It is newest at the bottom and follows new content only
 * while the user has not scrolled away.
 */
export function MessageList({
  messages,
  streamingRow,
  loading,
  requestActive,
  resetKey,
}: MessageListProps) {
  const streamingLength =
    (streamingRow?.content.length ?? 0) + (streamingRow?.reasoning.length ?? 0);
  const followKey = `${messages.length}:${streamingLength}`;
  const { scrollRef, pinned, onScroll, scrollToBottom } = useFollowTail(followKey, resetKey);

  const showStreaming = streamingLength > 0;
  const streamingIndex = messages.length > 0 ? messages[messages.length - 1].index + 1 : 0;
  const showIndicator = requestActive && !showStreaming;

  return (
    <div className="relative min-h-0 flex-1">
      <div
        ref={scrollRef}
        onScroll={onScroll}
        data-testid="transcript"
        className="h-full overflow-y-auto"
      >
        <div className="flex flex-col gap-3 p-4">
          {messages.map(({ index, message }) => (
            <MessageBubble key={index} index={index} message={message} />
          ))}
          {showStreaming && streamingRow && (
            <MessageBubble
              index={streamingIndex}
              streaming
              message={{
                role: 'assistant',
                content: streamingRow.content,
                metadata: { ...(streamingRow.metadata ?? {}), reasoning: streamingRow.reasoning },
              }}
            />
          )}
          {showIndicator && (
            <div
              data-testid="request-active"
              role="status"
              className="flex items-center gap-2 text-cl-small text-(--cl-text-secondary)"
            >
              <Spinner className="size-3.5" />
              <span>Working…</span>
            </div>
          )}
          {messages.length === 0 && !loading && !showStreaming && (
            <p data-testid="transcript-empty" className="text-cl-small text-(--cl-text-muted)">
              No messages yet. Send one to start.
            </p>
          )}
        </div>
      </div>
      {!pinned && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          data-testid="scroll-to-bottom"
          aria-label="Scroll to latest"
          className="absolute bottom-3 left-1/2 -translate-x-1/2"
          onClick={scrollToBottom}
        >
          <ArrowDownIcon />
          Latest
        </Button>
      )}
    </div>
  );
}
