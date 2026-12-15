import { useState } from 'react';
import { parseOptionalInt } from '@crystal-lattice/frontend-sdk';

import { Button } from '../../ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '../../ui/dialog';
import { Input } from '../../ui/input';

/** The loaded range as the user types it: start and end message indexes. */
export interface MessageRangeText {
  startText: string;
  endText: string;
}

/** The range the transcript opens on: the last fifty messages, as in the reference applications. */
export const DEFAULT_MESSAGE_RANGE: MessageRangeText = { startText: '-50', endText: '' };

export function isDefaultMessageRange(range: MessageRangeText): boolean {
  return range.startText.trim() === DEFAULT_MESSAGE_RANGE.startText && range.endText.trim() === '';
}

export interface MessageRangeDialogProps {
  open: boolean;
  /** The range to show when the dialog opens. */
  range: MessageRangeText;
  onCancel: () => void;
  onApply: (range: MessageRangeText) => void;
}

/**
 * The range parser of the shared SDK treats text that is not a number as an
 * empty field, so the fields are validated here instead of being silently
 * dropped.
 */
function isInvalid(text: string): boolean {
  return text.trim() !== '' && parseOptionalInt(text) === undefined;
}

/**
 * Lets the user set which messages the transcript loads.
 *
 * This is the "Message limit" of the reference applications: a "Message
 * range" dialog with a Start and an End field.
 */
export function MessageRangeDialog({ open, range, onCancel, onApply }: MessageRangeDialogProps) {
  const [startText, setStartText] = useState(range.startText);
  const [endText, setEndText] = useState(range.endText);
  const [error, setError] = useState<string | null>(null);

  const apply = () => {
    if (isInvalid(startText) || isInvalid(endText)) {
      setError('Enter a whole number in each field, or leave it empty.');
      return;
    }
    setError(null);
    onApply({ startText: startText.trim(), endText: endText.trim() });
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          onCancel();
        }
      }}
    >
      <DialogContent
        data-testid="message-range-dialog"
        showCloseButton={false}
        className="max-w-sm"
      >
        <DialogHeader>
          <DialogTitle>Message range</DialogTitle>
          <DialogDescription>
            Loads messages from Start to End. A negative number counts from the newest message.
            Leave End empty to reach the latest.
          </DialogDescription>
        </DialogHeader>
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            apply();
          }}
        >
          <label className="flex flex-col gap-1 text-cl-secondary">
            Start
            <Input
              data-testid="range-start"
              value={startText}
              onChange={(event) => setStartText(event.target.value)}
              placeholder="e.g. -50"
              autoComplete="off"
            />
          </label>
          <label className="flex flex-col gap-1 text-cl-secondary">
            End
            <Input
              data-testid="range-end"
              value={endText}
              onChange={(event) => setEndText(event.target.value)}
              placeholder="optional"
              autoComplete="off"
            />
          </label>
          {error ? (
            <p
              role="alert"
              data-testid="range-error"
              className="text-cl-secondary text-(--cl-danger)"
            >
              {error}
            </p>
          ) : null}
          <DialogFooter>
            <Button type="button" variant="ghost" data-testid="range-cancel" onClick={onCancel}>
              Cancel
            </Button>
            <Button type="submit" data-testid="range-apply">
              Apply
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
