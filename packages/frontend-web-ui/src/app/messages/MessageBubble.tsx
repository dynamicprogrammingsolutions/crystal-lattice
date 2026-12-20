import { useState, type ReactNode } from 'react';
import type { ApiMessage } from '@crystal-lattice/frontend-sdk';
import { selectDisplayContent, selectSingleLineContent } from '@crystal-lattice/frontend-sdk';
import { ChevronRight } from 'lucide-react';
import { cn } from '../../ui/cn';
import { Button } from '../../ui/button';
import { useUiComponents } from '../UiComponents';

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
  /** The short line shown below the label while collapsed, so the user knows there is hidden content. */
  hint?: string | null;
  /** A one-line preview shown in the label row itself while collapsed. */
  preview?: string | null;
  testId: string;
  children: ReactNode;
}

/** A block that is collapsed by default and height-limited with its own scroll when expanded. */
function CollapsibleBlock({
  label,
  hint = null,
  preview = null,
  testId,
  children,
}: CollapsibleBlockProps) {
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
        <span className="truncate">
          {label}
          {!open && preview ? <span data-testid={`${testId}-preview`}>: {preview}</span> : null}
        </span>
      </CollapsibleTrigger>
      {open ? (
        <CollapsibleContent
          data-testid={`${testId}-content`}
          className="mt-1 max-h-56 overflow-auto rounded border border-(--cl-border) bg-(--cl-surface-alt) p-(--cl-box-padding) text-cl-code wrap-break-word whitespace-pre-wrap"
        >
          {children}
        </CollapsibleContent>
      ) : hint ? (
        <p
          data-testid={`${testId}-hint`}
          className="mt-0.5 truncate pl-5 text-cl-tiny text-(--cl-text-muted)"
        >
          {hint}
        </p>
      ) : null}
    </Collapsible>
  );
}

/** Assistant reasoning, when the message carries it. */
function selectReasoning(message: ApiMessage): string {
  const reasoning = message.metadata?.reasoning;
  return typeof reasoning === 'string' && reasoning.trim() ? reasoning : '';
}

/**
 * Reasoning as one line, for the preview shown while it is collapsed. The
 * label row truncates it.
 */
function reasoningPreview(reasoning: string): string | null {
  const singleLine = reasoning.replace(/\s+/g, ' ').trim();
  return singleLine ? singleLine : null;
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
 * collapsed by default and shows a one-line preview. Tool output is collapsed
 * by default with a short hint. This follows the message rendering rules of
 * the reference applications.
 *
 * Box standard: a box has 8px padding and its edge is 8px from the list
 * edge, so its text sits 16px in, level with plain text on both sides. The
 * sides of the text are aligned, not the sides of the elements. Bubbles get
 * there by reaching into the transcript's padding by their own padding.
 */
interface WithSourceToggleProps {
  index: number;
  role: 'user' | 'assistant';
  content: string;
  /** The look of the bubble around the source, the same as around the rendered form. */
  className: string;
  children: ReactNode;
}

/**
 * A message that is Markdown, with the way to see its source instead. The
 * way is below the bubble, not in it: the bubble's text stays exactly the
 * message.
 */
function WithSourceToggle({ index, role, content, className, children }: WithSourceToggleProps) {
  const [showSource, setShowSource] = useState(false);
  return (
    // The way to the source is a row of its own below the message. It will
    // move to the bar of actions of a message once there is one.
    <div className="flex flex-col gap-0.5">
      {showSource ? (
        <pre
          data-testid={`message-${index}`}
          data-role={role}
          data-source="true"
          className={cn('font-mono text-cl-code wrap-break-word whitespace-pre-wrap', className)}
        >
          {content}
        </pre>
      ) : (
        children
      )}
      <div className="flex justify-end">
        <Button
          type="button"
          variant="ghost"
          size="xs"
          aria-pressed={showSource}
          aria-label={showSource ? 'Show rendered' : 'Show source'}
          data-testid={`message-${index}-source-toggle`}
          onClick={() => setShowSource((shown) => !shown)}
        >
          {showSource ? 'Show rendered' : 'Show source'}
        </Button>
      </div>
    </div>
  );
}

export function MessageBubble({ index, message, streaming = false }: MessageBubbleProps) {
  const role = message.role || 'unknown';
  const content = selectDisplayContent(message);
  const reasoning = selectReasoning(message);
  // The Markdown of a message: the shell's component, where it gave one.
  const ui = useUiComponents();

  let bubble: ReactNode;
  switch (role) {
    case 'user':
      bubble = (
        <WithSourceToggle
          index={index}
          role="user"
          content={content}
          className="-mx-(--cl-box-padding) rounded-md bg-(--cl-bubble-user-bg) px-(--cl-box-padding) py-2 text-(--cl-bubble-user-text)"
        >
          <article data-testid={`message-${index}`} data-role="user">
            <div className="-mx-(--cl-box-padding) rounded-md bg-(--cl-bubble-user-bg) px-(--cl-box-padding) py-2 font-mono text-cl-message text-(--cl-bubble-user-text)">
              <ui.Markdown source={content} streaming={streaming} />
            </div>
          </article>
        </WithSourceToggle>
      );
      break;
    case 'system':
      bubble = (
        <article
          data-testid={`message-${index}`}
          data-role="system"
          className="-mx-(--cl-box-padding) rounded-md border border-(--cl-bubble-system-border) px-(--cl-box-padding) py-2 font-mono text-cl-secondary italic wrap-break-word whitespace-pre-wrap text-(--cl-text)"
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
          className="-mx-(--cl-box-padding) rounded-md border border-(--cl-bubble-system-border) bg-(--cl-bubble-tool-bg) px-(--cl-box-padding) py-2 font-mono"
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
        <WithSourceToggle index={index} role="assistant" content={content} className="">
          <article
            data-testid={`message-${index}`}
            data-role="assistant"
            className="flex flex-col gap-1 font-mono"
          >
            {reasoning && (
              <CollapsibleBlock
                label="Reasoning"
                preview={reasoningPreview(reasoning)}
                testId={`message-${index}-reasoning`}
              >
                {reasoning}
              </CollapsibleBlock>
            )}
            <div data-testid={`message-${index}-content`}>
              <ui.Markdown source={content} streaming={streaming} />
            </div>
          </article>
        </WithSourceToggle>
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
