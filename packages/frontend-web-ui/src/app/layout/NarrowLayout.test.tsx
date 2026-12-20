import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NarrowLayout } from './NarrowLayout';
import type { LayoutSlots } from './types';

afterEach(cleanup);

function renderLayout(overrides: Partial<LayoutSlots> = {}) {
  render(
    <NarrowLayout
      connection={
        <div data-testid="stub-connection">
          <div data-testid="stub-connection-header">The connection view</div>
          <input aria-label="Address" defaultValue="" />
        </div>
      }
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

const isShown = (element: HTMLElement): boolean => element.hidden !== true;

describe('NarrowLayout', () => {
  it('keeps the bar above the pages, opens on the conversation, and keeps the other pages out of sight', () => {
    renderLayout();
    const bar = screen.getByTestId('narrow-action-bar');
    const main = screen.getByTestId('narrow-main');
    expect(bar.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(main.hidden).toBe(false);
    expect(within(main).getByTestId('stub-conversation')).toBeTruthy();
    expect(screen.getByTestId('narrow-sessions-page').hidden).toBe(true);
    expect(screen.getByTestId('narrow-connection-page').hidden).toBe(true);
    expect(within(bar).getAllByRole('tab')).toHaveLength(3);
    expect(within(bar).getByRole('tab', { selected: true })).toBe(
      screen.getByTestId('narrow-conversation'),
    );
  });

  it('shows the connection status on its tab, and opens the connection page from it', () => {
    renderLayout({ connectionStatus: <span data-testid="stub-status">Linked</span> });
    const tab = screen.getByTestId('narrow-connection');
    expect(tab.getAttribute('role')).toBe('tab');
    expect(
      within(screen.getByTestId('narrow-action-bar')).getByTestId('stub-status').textContent,
    ).toBe('Linked');
    expect(tab.getAttribute('aria-selected')).toBe('false');

    fireEvent.click(tab);

    expect(tab.getAttribute('aria-selected')).toBe('true');
    expect(isShown(screen.getByTestId('narrow-connection-page'))).toBe(true);
    expect(
      within(screen.getByTestId('narrow-connection-page')).getByTestId('stub-connection'),
    ).toBeTruthy();
    expect(screen.getByTestId('narrow-main').hidden).toBe(true);
  });

  it('opens the sessions from the bar, keeps them for a click that is not a session, and shows the conversation on a choice', () => {
    renderLayout();
    fireEvent.click(screen.getByTestId('narrow-sessions'));
    const page = screen.getByTestId('narrow-sessions-page');
    expect(isShown(page)).toBe(true);
    expect(within(page).getByTestId('stub-sessions')).toBeTruthy();
    expect(screen.getByTestId('narrow-main').hidden).toBe(true);

    fireEvent.click(within(page).getByTestId('stub-list-header'));
    expect(isShown(screen.getByTestId('narrow-sessions-page'))).toBe(true);

    fireEvent.click(within(page).getByText('Second session'));
    expect(screen.getByTestId('narrow-sessions-page').hidden).toBe(true);
    expect(isShown(screen.getByTestId('narrow-main'))).toBe(true);
  });

  it('returns to the conversation from its tab', () => {
    renderLayout();
    fireEvent.click(screen.getByTestId('narrow-connection'));
    expect(isShown(screen.getByTestId('narrow-connection-page'))).toBe(true);

    fireEvent.click(screen.getByTestId('narrow-conversation'));

    expect(screen.getByTestId('narrow-connection-page').hidden).toBe(true);
    expect(isShown(screen.getByTestId('narrow-main'))).toBe(true);
  });

  it('moves between the pages with the arrow keys', () => {
    renderLayout();
    const conversation = screen.getByTestId('narrow-conversation');
    conversation.focus();
    expect(document.activeElement).toBe(conversation);

    fireEvent.keyDown(conversation, { key: 'ArrowRight' });
    expect(screen.getByTestId('narrow-sessions').getAttribute('aria-selected')).toBe('true');
    expect(document.activeElement).toBe(screen.getByTestId('narrow-sessions'));

    fireEvent.keyDown(document.activeElement!, { key: 'ArrowRight' });
    expect(screen.getByTestId('narrow-connection').getAttribute('aria-selected')).toBe('true');

    // Past the last page, the first one; the unselected tabs are not reached by Tab.
    fireEvent.keyDown(document.activeElement!, { key: 'ArrowRight' });
    expect(conversation.getAttribute('aria-selected')).toBe('true');
    expect(screen.getByTestId('narrow-sessions').tabIndex).toBe(-1);

    // Before the first page, the last one.
    fireEvent.keyDown(document.activeElement!, { key: 'ArrowLeft' });
    expect(screen.getByTestId('narrow-connection').getAttribute('aria-selected')).toBe('true');
    expect(isShown(screen.getByTestId('narrow-connection-page'))).toBe(true);
  });

  it('keeps the place of a page while another is shown', () => {
    renderLayout();
    const main = screen.getByTestId('narrow-main');
    main.scrollTop = 240;

    fireEvent.click(screen.getByTestId('narrow-connection'));
    const address = within(screen.getByTestId('narrow-connection-page')).getByLabelText('Address');
    fireEvent.change(address, { target: { value: '10.0.0.5:8000' } });

    fireEvent.click(screen.getByTestId('narrow-sessions'));
    fireEvent.click(screen.getByTestId('narrow-conversation'));

    // The same element, so nothing of the conversation was built again.
    expect(screen.getByTestId('narrow-main')).toBe(main);
    expect(main.scrollTop).toBe(240);

    fireEvent.click(screen.getByTestId('narrow-connection'));
    expect(within(screen.getByTestId('narrow-connection-page')).getByLabelText('Address')).toBe(
      address,
    );
    expect((address as HTMLInputElement).value).toBe('10.0.0.5:8000');
  });

  it('places the new-session action of the host in the bar, on every page', () => {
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

    fireEvent.click(screen.getByTestId('narrow-sessions'));
    expect(within(screen.getByTestId('narrow-action-bar')).getByText('New')).toBeTruthy();
  });

  it('works without the optional slots', () => {
    renderLayout();
    const bar = screen.getByTestId('narrow-action-bar');
    expect(within(bar).getByTestId('narrow-connection').textContent).toBe('Connect');
    expect(within(bar).getByText('Sessions')).toBeTruthy();
  });
});
