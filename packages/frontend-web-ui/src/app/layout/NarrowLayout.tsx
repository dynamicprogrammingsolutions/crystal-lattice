import type { MouseEvent } from 'react';
import { useState } from 'react';

import { ChevronDownIcon } from 'lucide-react';

import { Button } from '../../ui/button';
import { Dialog, DialogClose, DialogContent, DialogTitle } from '../../ui/dialog';
import type { LayoutSlots } from './types';

/** The view that is open over the conversation, if any. */
type Sheet = 'connection' | 'sessions' | null;

/** A dialog that fills the width and most of the height of a narrow panel. */
const SHEET_CLASSES =
  'grid h-[calc(100%-1.5rem)] w-[calc(100%-1.5rem)] max-w-[calc(100%-1.5rem)] grid-rows-[minmax(0,1fr)_auto] gap-0 overflow-hidden p-0 sm:max-w-[calc(100%-1.5rem)]';

/**
 * The layout for a narrow host, such as a side panel. There is no room for a
 * list beside the conversation, so the important actions sit in a bar at the
 * top, and the session list and the connection view open over the
 * conversation when they are needed. The views are the ones every layout
 * gets.
 */
export function NarrowLayout({
  connection,
  sessions,
  conversation,
  connectionStatus,
  newSessionAction,
}: LayoutSlots) {
  const [sheet, setSheet] = useState<Sheet>(null);

  // Choosing a session ends the visit to the list, whichever session it was.
  const closeAfterSessionChoice = (event: MouseEvent<HTMLDivElement>) => {
    if ((event.target as HTMLElement).closest('[data-session-id]')) {
      setSheet(null);
    }
  };

  return (
    <div
      data-testid="layout-narrow"
      className="flex h-full min-h-0 w-full flex-col bg-(--cl-background) text-(--cl-text)"
    >
      <header
        data-testid="narrow-action-bar"
        className="flex shrink-0 items-center gap-1 border-b border-(--cl-border) bg-(--cl-surface) px-2 py-1.5"
      >
        <Button
          type="button"
          variant="ghost"
          size="sm"
          data-testid="narrow-connection"
          aria-label="Connection"
          aria-expanded={sheet === 'connection'}
          className="min-w-0"
          onClick={() => setSheet(sheet === 'connection' ? null : 'connection')}
        >
          {connectionStatus ?? 'Connect'}
          <ChevronDownIcon data-icon="inline-end" />
        </Button>
        <div className="ml-auto flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            data-testid="narrow-sessions"
            aria-expanded={sheet === 'sessions'}
            onClick={() => setSheet(sheet === 'sessions' ? null : 'sessions')}
          >
            Sessions
          </Button>
          {newSessionAction}
        </div>
      </header>

      <main data-testid="narrow-main" className="flex min-h-0 flex-1 flex-col">
        {conversation}
      </main>

      <Dialog
        open={sheet === 'connection'}
        onOpenChange={(open) => {
          if (!open) {
            setSheet(null);
          }
        }}
      >
        <DialogContent
          data-testid="narrow-connection-dialog"
          showCloseButton={false}
          className={SHEET_CLASSES}
        >
          <DialogTitle className="sr-only">Connection</DialogTitle>
          <div className="flex min-h-0 flex-col overflow-y-auto">{connection}</div>
          <div
            data-testid="narrow-connection-footer"
            className="flex shrink-0 justify-end border-t border-(--cl-border) p-1.5"
          >
            <DialogClose
              render={<Button variant="ghost" size="sm" data-testid="narrow-connection-close" />}
            >
              Back to conversation
            </DialogClose>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog
        open={sheet === 'sessions'}
        onOpenChange={(open) => {
          if (!open) {
            setSheet(null);
          }
        }}
      >
        <DialogContent
          data-testid="narrow-sessions-dialog"
          showCloseButton={false}
          className={SHEET_CLASSES}
          onClickCapture={closeAfterSessionChoice}
        >
          <DialogTitle className="sr-only">Sessions</DialogTitle>
          <div className="flex min-h-0 flex-col overflow-y-auto">{sessions}</div>
          <div
            data-testid="narrow-sessions-footer"
            className="flex shrink-0 justify-end border-t border-(--cl-border) p-1.5"
          >
            <DialogClose
              render={<Button variant="ghost" size="sm" data-testid="narrow-sessions-close" />}
            >
              Back to conversation
            </DialogClose>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
