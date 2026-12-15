import { useState, type ReactNode } from 'react';
import type { ApiMessage } from '@crystal-lattice/frontend-sdk';
import { selectDisplayContent, selectSingleLineContent } from '@crystal-lattice/frontend-sdk';
import { ChevronRight } from 'lucide-react';
import { cn } from 'cn';

import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '../../ui/collapsible';

export interface MessageBubbleProps {
  /** The message index in the session. */
  index: number;
  message: ApiMessage;
  /** True for the in-progress assistant row that is not a message yet. */
  streaming?: boolean;
}

interface CollapsibleBlockProps {
  label: string;
  /** The short line shown while collapsed, so the user knows there is hidden content. */
  hint: string | null;
  testId: string;
  children: ReactNode;
}

/** A block that is collapsed by default and height-limited with its own scroll when expanded. */
function CollapsibleBlock({ label, hint, testId, children }: CollapsibleBlockProps) {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible open={open} onOpenChange={setOpen} data-testid={testId} className="min-w-0">
      <CollapsibleTrigger
        data-testid={`${testId}-toggle`}
        aria-label={`${label}: ${open ? 'hide' : 'show'}`}
        className="flex max-w-full items-center gap-1 rounded text-left text-cl-small text-(--cl-text-secondary) hover:text-(--cl-text) focus-visible:outline-2 focus-visible:outline-(--cl-ring)"
      >
        <ChevronRight
          aria-hidden
          className={cn('size-3.5 shrink-0 transition-transform', open && 'rotate-90')}
        />
        <span className="truncate">{label}</span>
      </CollapsibleTrigger>
      {open ? (
        <CollapsibleContent
          data-testid={`${testId}-content`}
          className="mt-1 max-h-56 overflow-auto rounded border border-(--cl-border) bg-(--cl-surface-alt) p-2 text-cl-code wrap-break-word whitespace-pre-wrap"
        >
          {children}
        </CollapsibleContent>
      ) : (
        hint && (
          <p
            data-testid={`${testId}-hint`}
            className="mt-0.5 truncate pl-5 text-cl-tiny text-(--cl-text-muted)"
          >
            {hint}
          </p>
        )
      )}
    </Collapsible>
  );
}

/** Assistant reasoning, when the message carries it. */
function selectReasoning(message: ApiMessage): string {
  const reasoning = message.metadata?.reasoning;
  return typeof reasoning === 'string' && reasoning.trim() ? reasoning : '';
}

const TOOL_HINT_MAX_LENGTH = 120;

/**
 * The short line shown while tool output is collapsed: the server's summary
 * when it provides one, otherwise the first line of the output.
 */
function selectToolHint(message: ApiMessage, content: string): string {
  const summary = selectSingleLineContent(message);
  if (summary) {
    return summary;
  }
  const firstLine =
    content
      .split('\n')
      .find((line) => line.trim())
      ?.trim() ?? '';
  return firstLine.slice(0, TOOL_HINT_MAX_LENGTH) || 'Tool output';
}

/**
 * One transcript row, dispatched by role.
 *
 * Assistant content is always shown; reasoning is a separate block that is
 * collapsed by default. Tool output is collapsed by default with a short
 * hint. This follows the message rendering rules of the mobile application.
 */
export function MessageBubble({ index, message, streaming = false }: MessageBubbleProps) {
  const role = message.role || 'unknown';
  const content = selectDisplayContent(message);
  const reasoning = selectReasoning(message);

  let bubble: ReactNode;
  switch (role) {
    case 'user':
      bubble = (
        <article data-testid={`message-${index}`} data-role="user" className="flex">
          <div className="max-w-[85%] rounded-lg bg-(--cl-bubble-user-bg) px-3 py-2 font-mono text-cl-message wrap-break-word whitespace-pre-wrap text-(--cl-bubble-user-text)">
            {content}
          </div>
        </article>
      );
      break;
    case 'system':
      bubble = (
        <article
          data-testid={`message-${index}`}
          data-role="system"
          className="rounded-md border border-(--cl-bubble-system-border) px-3 py-2 font-mono text-cl-secondary italic wrap-break-word whitespace-pre-wrap text-(--cl-text)"
        >
          {content}
        </article>
      );
      break;
    case 'tool':
      bubble = (
        <article
          data-testid={`message-${index}`}
          data-role="tool"
          className="rounded-md border border-(--cl-border) bg-(--cl-bubble-tool-bg) p-2 font-mono"
        >
          <CollapsibleBlock
            label={`[${index}] Tool`}
            hint={selectToolHint(message, content)}
            testId={`message-${index}-tool`}
          >
            {content || 'No content'}
          </CollapsibleBlock>
        </article>
      );
      break;
    case 'assistant':
      bubble = (
        <article
          data-testid={`message-${index}`}
          data-role="assistant"
          className="flex flex-col gap-1 font-mono"
        >
          {reasoning && (
            <CollapsibleBlock
              label="Reasoning"
              hint="Reasoning"
              testId={`message-${index}-reasoning`}
            >
              {reasoning}
            </CollapsibleBlock>
          )}
          <div
            data-testid={`message-${index}-content`}
            className="text-cl-message wrap-break-word whitespace-pre-wrap"
          >
            {content}
          </div>
        </article>
      );
      break;
    default:
      bubble = (
        <article
          data-testid={`message-${index}`}
          data-role={role}
          className="font-mono text-cl-message wrap-break-word whitespace-pre-wrap"
        >
          {content}
        </article>
      );
  }

  if (!streaming) {
    return bubble;
  }
  return <div data-testid="streaming-message">{bubble}</div>;
}
