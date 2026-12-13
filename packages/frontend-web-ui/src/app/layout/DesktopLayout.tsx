import { Separator } from '../../ui/separator';
import type { LayoutSlots } from './types';

/**
 * The desktop layout: a sidebar with the connection and the session list
 * beside the conversation. There are no session tabs and no history or
 * watchlist rail in this first version.
 */
export function DesktopLayout({ connection, sessions, conversation }: LayoutSlots) {
  return (
    <div
      data-testid="layout-desktop"
      className="flex h-full min-h-0 w-full bg-(--cl-background) text-(--cl-text)"
    >
      <aside className="flex w-72 shrink-0 flex-col border-r border-(--cl-border) bg-(--cl-surface)">
        {connection}
        <Separator className="bg-(--cl-divider)" />
        <div className="flex min-h-0 flex-1 flex-col">{sessions}</div>
      </aside>
      <main className="flex min-w-0 flex-1 flex-col">{conversation}</main>
    </div>
  );
}
