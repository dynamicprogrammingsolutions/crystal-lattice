import { useState, type ReactElement } from 'react';
import { parseOptionalInt } from '@crystal-lattice/frontend-sdk';

import { Button } from '../../ui/button';
import { Input } from '../../ui/input';
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverTitle,
  PopoverTrigger,
} from '../../ui/popover';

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

/**
 * The range parser of the shared SDK treats text that is not a number as an
 * empty field, so the fields are validated here instead of being silently
 * dropped.
 */
function isInvalid(text: string): boolean {
  return text.trim() !== '' && parseOptionalInt(text) === undefined;
}

export interface MessageRangePopoverProps {
  open: boolean;
  /** The range to show when the popover opens. */
  range: MessageRangeText;
  /** The control that opens the popover, the "Message limit" button of the conversation. */
  trigger: ReactElement;
  onOpenChange: (open: boolean) => void;
  onApply: (range: MessageRangeText) => void;
}

/**
 * Lets the user set which messages the transcript loads.
 *
 * This is the "Message limit" of the reference applications: a "Message
 * range" popover with a Start and an End field. It opens next to its control
 * and leaves the conversation in place behind it. The form is built again
 * each time the popover opens, so it starts from the range in use.
 */
export function MessageRangePopover({
  open,
  range,
  trigger,
  onOpenChange,
  onApply,
}: MessageRangePopoverProps) {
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
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger render={trigger} />
      <PopoverContent data-testid="message-range-popover" className="w-72">
        <div className="flex flex-col gap-1">
          <PopoverTitle>Message range</PopoverTitle>
          <PopoverDescription>
            Loads messages from Start to End. A negative number counts from the newest message.
            Leave End empty to reach the latest.
          </PopoverDescription>
        </div>
        <form
          className="mt-(--cl-box-padding) flex flex-col gap-3"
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
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="ghost"
              data-testid="range-cancel"
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </Button>
            <Button type="submit" data-testid="range-apply">
              Apply
            </Button>
          </div>
        </form>
      </PopoverContent>
    </Popover>
  );
}
