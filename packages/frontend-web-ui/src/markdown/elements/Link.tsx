import { useEffect, useState, type ReactNode } from 'react';
import { ContextMenu } from '@base-ui/react/context-menu';
import { Link2Icon } from 'lucide-react';

import { Button } from '../../ui/button';
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverTitle,
  PopoverTrigger,
} from '../../ui/popover';
import type { LinkAction } from '../types';
import { COPY_STATE_TEXT, type CopyState } from './CopyButton';

/** How the text of a link looks. */
export type LinkAppearance = 'link' | 'code' | 'text';

const APPEARANCE_CLASS: Record<LinkAppearance, string> = {
  link: 'cl-link-look-link',
  code: 'cl-link-look-code',
  text: 'cl-link-look-text',
};

export interface LinkProps {
  children: ReactNode;
  /**
   * Where the link leads, as text: shown when asked for, where one press
   * selects it whole, and on hover.
   */
  text: string;
  /**
   * What can be done with the link, in the order shown. A click on the link
   * does the first that opens. A right click offers all of them.
   */
  actions?: readonly LinkAction[];
  /** The icon beside the link, in the shell's own look. */
  icon?: ReactNode;
  appearance?: LinkAppearance;
  /** The title of what asks for the link's address. */
  popoverTitle?: ReactNode;
  /** A line under the address there, as a position in a file. */
  detail?: ReactNode;
  /** A word next to the link, as what became of an action. */
  note?: ReactNode;
  /** The base of the test ids of the element. */
  testId?: string;
}

/**
 * The element of a link in a message.
 *
 * Its text, the icon beside it, and a right click give the actions the shell
 * made for it. The element does not know what a web address or a file is: a
 * shell composes it (`<Link text actions icon>…</Link>`), and a shell that
 * wants another element altogether passes its own to the renderer.
 */
export function Link({
  children,
  text,
  actions = [],
  icon,
  appearance = 'link',
  popoverTitle = 'Link',
  detail,
  note,
  testId = 'link',
}: LinkProps) {
  const [open, setOpen] = useState(false);
  // After an action that copies, the buttons say so for a moment.
  const [copyState, setCopyState] = useState<CopyState>('idle');
  useEffect(() => {
    if (copyState === 'idle') {
      return;
    }
    const timer = setTimeout(() => setCopyState('idle'), 1500);
    return () => clearTimeout(timer);
  }, [copyState]);

  const opener = actions.find((action) => action.kind === 'open');
  const hasActions = actions.length > 0;

  const run = async (action: LinkAction) => {
    // A way that opens takes the user elsewhere; a copy stays to say so.
    if (action.kind === 'open') {
      setOpen(false);
    }
    try {
      await action.run();
      if (action.kind === 'copy') {
        setCopyState('copied');
      }
    } catch {
      // A way that failed is the shell's to say.
      if (action.kind === 'copy') {
        setCopyState('failed');
      }
    }
  };

  const caption = (action: LinkAction): string =>
    action.kind === 'copy' && copyState !== 'idle' ? COPY_STATE_TEXT[copyState] : action.label;

  return (
    <ContextMenu.Root>
      <ContextMenu.Trigger render={<span className="cl-link" />}>
        {opener ? (
          <button
            type="button"
            className={`cl-link-target ${APPEARANCE_CLASS[appearance]}`}
            data-testid={testId}
            title={text}
            onClick={() => void run(opener)}
          >
            {children}
          </button>
        ) : (
          <span className={`cl-link-target ${APPEARANCE_CLASS[appearance]}`} data-testid={testId}>
            {children}
          </span>
        )}
        {hasActions ? (
          <Popover open={open} onOpenChange={setOpen}>
            <PopoverTrigger
              render={
                <button
                  type="button"
                  className="cl-link-actions"
                  data-testid={`${testId}-actions`}
                  aria-label={`Actions for ${text}`}
                />
              }
            >
              {icon ?? <Link2Icon aria-hidden="true" />}
            </PopoverTrigger>
            <PopoverContent className="w-80" data-testid={`${testId}-popover`}>
              <PopoverTitle className="text-cl-tiny">{popoverTitle}</PopoverTitle>
              <PopoverDescription className="text-cl-tiny">
                {/* One press selects the whole address. */}
                <span className="cl-link-url" data-testid={`${testId}-address`} tabIndex={0}>
                  {text}
                </span>
                {detail ? (
                  <span className="cl-link-detail" data-testid={`${testId}-detail`}>
                    {detail}
                  </span>
                ) : null}
              </PopoverDescription>
              <div className="mt-2 flex flex-wrap gap-2">
                {actions.map((action) => (
                  <Button
                    key={action.id}
                    type="button"
                    size="sm"
                    variant="outline"
                    data-testid={`${testId}-${action.id}`}
                    onClick={() => void run(action)}
                  >
                    {caption(action)}
                  </Button>
                ))}
              </div>
            </PopoverContent>
          </Popover>
        ) : null}
        {note ? (
          <span className="cl-link-note" role="status" data-testid={`${testId}-note`}>
            {note}
          </span>
        ) : null}
      </ContextMenu.Trigger>
      {hasActions ? (
        <ContextMenu.Portal>
          <ContextMenu.Positioner className="z-50">
            <ContextMenu.Popup className="cl-link-menu" data-testid={`${testId}-menu`}>
              {actions.map((action) => (
                <ContextMenu.Item
                  key={action.id}
                  className="cl-menu-item"
                  data-testid={`${testId}-menu-${action.id}`}
                  onClick={() => void run(action)}
                >
                  {action.label}
                </ContextMenu.Item>
              ))}
            </ContextMenu.Popup>
          </ContextMenu.Positioner>
        </ContextMenu.Portal>
      ) : null}
    </ContextMenu.Root>
  );
}
