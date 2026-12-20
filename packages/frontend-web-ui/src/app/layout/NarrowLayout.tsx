import { useState, type KeyboardEvent, type MouseEvent } from 'react';

import { Button } from '../../ui/button';
import type { LayoutSlots } from './types';

/**
 * The pages of the narrow layout, in the order of their tabs. The
 * conversation comes first and is the page that opens.
 */
const PAGES = [
  { id: 'conversation', label: 'Conversation', testId: 'narrow-conversation' },
  { id: 'sessions', label: 'Sessions', testId: 'narrow-sessions' },
  { id: 'connection', label: 'Connection', testId: 'narrow-connection' },
] as const;

type Page = (typeof PAGES)[number]['id'];

const tabId = (page: Page): string => `narrow-tab-${page}`;
const panelId = (page: Page): string => `narrow-page-${page}`;

/** The tab of the page that is shown reads as chosen. */
const TAB_CLASSES = 'aria-selected:bg-(--cl-primary-muted) aria-selected:text-(--cl-text)';

/** A page fills the area below the bar. */
const PAGE_CLASSES = 'flex min-h-0 flex-1 flex-col';

/**
 * The layout for a narrow host, such as a side panel. There is no room for a
 * list beside the conversation, so the bar at the top switches between three
 * pages of their own: the conversation, the sessions, and the connection. A
 * page that is not shown stays mounted and keeps its place. The views are
 * the ones every layout gets.
 */
export function NarrowLayout({
  connection,
  sessions,
  conversation,
  connectionStatus,
  newSessionAction,
}: LayoutSlots) {
  const [active, setActive] = useState<Page>('conversation');

  // Choosing a session shows the conversation of the session that was chosen.
  const showConversationAfterSessionChoice = (event: MouseEvent<HTMLDivElement>) => {
    if ((event.target as HTMLElement).closest('[data-session-id]')) {
      setActive('conversation');
    }
  };

  // The arrow keys move between the pages, as in a set of tabs.
  const moveBetweenPages = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') {
      return;
    }
    event.preventDefault();
    const current = PAGES.findIndex((page) => page.id === active);
    const step = event.key === 'ArrowRight' ? 1 : -1;
    const next = PAGES[(current + step + PAGES.length) % PAGES.length];
    setActive(next.id);
    document.getElementById(tabId(next.id))?.focus();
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
        <div
          role="tablist"
          aria-label="Pages"
          className="flex min-w-0 items-center gap-0.5"
          onKeyDown={moveBetweenPages}
        >
          {PAGES.map((page) => (
            <Button
              key={page.id}
              type="button"
              role="tab"
              variant="ghost"
              size="sm"
              id={tabId(page.id)}
              data-testid={page.testId}
              aria-selected={active === page.id}
              aria-controls={panelId(page.id)}
              tabIndex={active === page.id ? 0 : -1}
              className={TAB_CLASSES}
              onClick={() => setActive(page.id)}
            >
              {page.id === 'connection' ? (connectionStatus ?? 'Connect') : page.label}
            </Button>
          ))}
        </div>
        {newSessionAction ? (
          <div className="ml-auto flex items-center gap-1">{newSessionAction}</div>
        ) : null}
      </header>

      <div
        role="tabpanel"
        id={panelId('conversation')}
        aria-labelledby={tabId('conversation')}
        data-testid="narrow-main"
        hidden={active !== 'conversation'}
        className={PAGE_CLASSES}
      >
        {conversation}
      </div>
      <div
        role="tabpanel"
        id={panelId('sessions')}
        aria-labelledby={tabId('sessions')}
        data-testid="narrow-sessions-page"
        hidden={active !== 'sessions'}
        className={`${PAGE_CLASSES} overflow-y-auto`}
        onClickCapture={showConversationAfterSessionChoice}
      >
        {sessions}
      </div>
      <div
        role="tabpanel"
        id={panelId('connection')}
        aria-labelledby={tabId('connection')}
        data-testid="narrow-connection-page"
        hidden={active !== 'connection'}
        className={`${PAGE_CLASSES} overflow-y-auto`}
      >
        {connection}
      </div>
    </div>
  );
}
