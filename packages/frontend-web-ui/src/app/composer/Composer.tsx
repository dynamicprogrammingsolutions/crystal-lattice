import { useState, type KeyboardEvent } from 'react';
import { cn } from '../../ui/cn';

import { Button } from '../../ui/button';
import { Spinner } from '../../ui/spinner';
import { Textarea } from '../../ui/textarea';

/** `send` appends the text and starts a request; `append` only appends; `resend` only starts a request. */
export type ComposerSubmitKind = 'send' | 'append' | 'resend';

export interface ComposerProps {
  /** There is no session to submit to. */
  disabled: boolean;
  /** A request is running in the session. */
  requestActive: boolean;
  /** A submission or cancellation is in progress. */
  busy: boolean;
  /** Handles a submission; resolves to true when the text was consumed. */
  onSubmit: (kind: ComposerSubmitKind, text: string) => Promise<boolean>;
  onCancelRequest: () => Promise<void>;
}

/** The message composer. Enter sends; Shift+Enter inserts a newline. */
export function Composer({
  disabled,
  requestActive,
  busy,
  onSubmit,
  onCancelRequest,
}: ComposerProps) {
  const [draft, setDraft] = useState('');
  const text = draft.trim();
  const canWrite = !disabled && !busy;

  const submit = async (kind: ComposerSubmitKind) => {
    if (!canWrite) {
      return;
    }
    if (kind !== 'resend' && !text) {
      return;
    }
    const accepted = await onSubmit(kind, text);
    if (accepted && kind !== 'resend') {
      setDraft('');
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void submit('send');
    }
  };

  return (
    <div
      data-testid="composer"
      className={cn(
        'flex flex-col gap-2 rounded-lg border border-(--cl-border) bg-(--cl-surface) p-2',
        disabled && 'opacity-60',
      )}
    >
      <Textarea
        data-testid="composer-input"
        aria-label="Message"
        placeholder={
          disabled
            ? 'Select a session to write a message.'
            : 'Write a message. Enter sends, Shift+Enter adds a line.'
        }
        value={draft}
        disabled={disabled}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={handleKeyDown}
        className="max-h-48 resize-none font-mono text-cl-message"
      />
      <div className="flex items-center gap-2">
        <Button
          type="button"
          data-testid="composer-send"
          disabled={!canWrite || !text || requestActive}
          onClick={() => void submit('send')}
        >
          {busy ? <Spinner className="size-3" /> : null}
          Send
        </Button>
        <Button
          type="button"
          variant="outline"
          data-testid="composer-append"
          disabled={!canWrite || !text}
          onClick={() => void submit('append')}
        >
          Append
        </Button>
        <Button
          type="button"
          variant="outline"
          data-testid="composer-resend"
          disabled={!canWrite || requestActive}
          onClick={() => void submit('resend')}
        >
          Resend
        </Button>
        {requestActive && (
          <Button
            type="button"
            variant="destructive"
            data-testid="composer-cancel"
            className="ml-auto"
            disabled={busy}
            onClick={() => void onCancelRequest()}
          >
            Cancel
          </Button>
        )}
      </div>
    </div>
  );
}
