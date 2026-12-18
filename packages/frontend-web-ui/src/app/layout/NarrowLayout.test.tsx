import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NarrowLayout } from './NarrowLayout';
import type { LayoutSlots } from './types';

afterEach(cleanup);

function renderLayout(overrides: Partial<LayoutSlots> = {}) {
  render(
    <NarrowLayout
      connection={<div data-testid="stub-connection">The connection view</div>}
      sessions={
        <div data-testid="stub-sessions">
          <div data-testid="stub-list-header">Sessions</div>
          <button type="button" data-session-id="s1">
            First session
          </button>
          <button type="button" data-session-id="s2">
            Second session
          </button>
        </div>
      }
      conversation={<div data-testid="stub-conversation">The conversation</div>}
      {...overrides}
    />,
  );
}

describe('NarrowLayout', () => {
  it('keeps the action bar above the conversation, and nothing beside it', () => {
    renderLayout();

    const bar = screen.getByTestId('narrow-action-bar');
    const main = screen.getByTestId('narrow-main');
    expect(bar.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(main).getByTestId('stub-conversation')).toBeTruthy();
    expect(screen.queryByTestId('stub-sessions')).toBeNull();
    expect(screen.queryByTestId('stub-connection')).toBeNull();
  });

  it('shows the connection status in the bar and opens the connection view from it', () => {
    renderLayout({ connectionStatus: <span data-testid="stub-status">Connected</span> });

    expect(
      within(screen.getByTestId('narrow-action-bar')).getByTestId('stub-status').textContent,
    ).toBe('Connected');
    expect(screen.getByTestId('narrow-connection').getAttribute('aria-expanded')).toBe('false');

    fireEvent.click(screen.getByTestId('narrow-connection'));

    expect(screen.getByTestId('narrow-connection').getAttribute('aria-expanded')).toBe('true');
    expect(
      within(screen.getByTestId('narrow-connection-dialog')).getByTestId('stub-connection'),
    ).toBeTruthy();
  });

  it('opens the session list from the bar, keeps it for a click that is not a session, and closes it on a choice', () => {
    renderLayout();

    fireEvent.click(screen.getByTestId('narrow-sessions'));
    const dialog = screen.getByTestId('narrow-sessions-dialog');
    expect(within(dialog).getByTestId('stub-sessions')).toBeTruthy();

    // A click in the list that is not on a session leaves it open.
    fireEvent.click(within(dialog).getByTestId('stub-list-header'));
    expect(screen.getByTestId('narrow-sessions-dialog')).toBeTruthy();

    // Choosing a session closes the list; the conversation stays.
    fireEvent.click(within(dialog).getByText('Second session'));
    expect(screen.queryByTestId('narrow-sessions-dialog')).toBeNull();
    expect(screen.getByTestId('stub-conversation')).toBeTruthy();
  });

  it('closes the connection view when its button is pressed again', () => {
    renderLayout();

    fireEvent.click(screen.getByTestId('narrow-connection'));
    fireEvent.click(screen.getByTestId('narrow-connection'));

    expect(screen.queryByTestId('narrow-connection-dialog')).toBeNull();
  });

  it('places the new-session action of the host in the bar', () => {
    const onNewSession = vi.fn();
    renderLayout({
      newSessionAction: (
        <button type="button" onClick={onNewSession}>
          New
        </button>
      ),
    });

    fireEvent.click(within(screen.getByTestId('narrow-action-bar')).getByText('New'));

    expect(onNewSession).toHaveBeenCalledTimes(1);
  });

  it('brings the conversation back from the Back button of either view', () => {
    renderLayout();

    fireEvent.click(screen.getByTestId('narrow-connection'));
    fireEvent.click(screen.getByTestId('narrow-connection-close'));
    expect(screen.queryByTestId('narrow-connection-dialog')).toBeNull();

    fireEvent.click(screen.getByTestId('narrow-sessions'));
    fireEvent.click(
      within(screen.getByTestId('narrow-sessions-dialog')).getByText('Back to conversation'),
    );
    expect(screen.queryByTestId('narrow-sessions-dialog')).toBeNull();
    expect(screen.getByTestId('stub-conversation')).toBeTruthy();
  });

  it('works without the optional slots', () => {
    renderLayout();

    const bar = screen.getByTestId('narrow-action-bar');
    expect(within(bar).getByTestId('narrow-connection').textContent).toBe('Connect');
    expect(within(bar).getByText('Sessions')).toBeTruthy();
    expect(within(bar).queryByText('New')).toBeNull();
  });
});
