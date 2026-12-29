import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';

import type { LinkAction } from '../types';
import { Link } from './Link';

afterEach(cleanup);

function actionsFor(target: string, copy: (text: string) => Promise<void>) {
  return [
    { id: 'copy', kind: 'copy', label: 'Copy link', run: () => copy(target) },
    { id: 'external', kind: 'open', label: 'Open', run: async () => undefined },
    { id: 'editor', kind: 'open', label: 'Open in editor', run: async () => undefined },
  ] as const satisfies readonly LinkAction[];
}

it('opens the link the first way that opens, and shows where it leads on hover', () => {
  const editor = vi.fn(async () => undefined);
  const external = vi.fn(async () => undefined);
  render(
    <Link
      text="https://example.com"
      actions={[
        { id: 'copy', kind: 'copy', label: 'Copy link', run: async () => undefined },
        { id: 'external', kind: 'open', label: 'Open', run: external },
        { id: 'editor', kind: 'open', label: 'Open in editor', run: editor },
      ]}
    >
      docs
    </Link>,
  );
  const link = screen.getByRole('button', { name: 'docs' });
  expect(link.getAttribute('title')).toBe('https://example.com');
  fireEvent.click(link);
  expect(external).toHaveBeenCalledTimes(1);
  expect(editor).not.toHaveBeenCalled();
});

it('offers the actions it was given, in their order, from the icon beside it and from a right click', async () => {
  const copy = vi.fn<(text: string) => Promise<void>>(async () => undefined);
  const editor = vi.fn(async () => undefined);
  render(
    <Link
      text="https://example.com/a"
      icon={<span data-testid="shell-icon" />}
      detail="Line 3"
      popoverTitle="File"
      testId="ref"
      actions={actionsFor('https://example.com/a', copy).map((action) =>
        action.id === 'editor' ? { ...action, run: editor } : action,
      )}
    >
      the guide
    </Link>,
  );
  const accessory = screen.getByTestId('ref-actions');
  // The icon is the one it was given.
  expect(within(accessory).getByTestId('shell-icon')).toBeTruthy();

  fireEvent.click(accessory);
  const popover = screen.getByTestId('ref-popover');
  expect(within(popover).getByText('File')).toBeTruthy();
  expect(within(popover).getByTestId('ref-address').textContent).toBe('https://example.com/a');
  expect(within(popover).getByTestId('ref-detail').textContent).toBe('Line 3');
  expect(
    within(popover)
      .getAllByRole('button')
      .map((button) => button.textContent),
  ).toEqual(['Copy link', 'Open', 'Open in editor']);

  fireEvent.click(within(popover).getByTestId('ref-copy'));
  expect(copy).toHaveBeenCalledWith('https://example.com/a');
  await waitForText(within(popover).getByTestId('ref-copy'), 'Copied');

  fireEvent.click(within(popover).getByTestId('ref-editor'));
  expect(editor).toHaveBeenCalledTimes(1);
  // The popover goes away once an action was taken.
  expect(screen.queryByTestId('ref-popover')).toBeNull();

  // A right click: the page's menu, and the event is canceled for the page.
  expect(fireEvent.contextMenu(screen.getByTestId('ref'))).toBe(false);
  const menu = screen.getByTestId('ref-menu');
  expect(
    within(menu)
      .getAllByRole('menuitem')
      .map((item) => item.textContent),
  ).toEqual(['Copy link', 'Open', 'Open in editor']);
});

it('says when a copy could not be made, and stays silent about a way that failed', async () => {
  render(
    <Link
      text="x"
      actions={[
        {
          id: 'copy',
          kind: 'copy',
          label: 'Copy link',
          run: async () => Promise.reject(new Error('no')),
        },
        {
          id: 'external',
          kind: 'open',
          label: 'Open',
          run: async () => Promise.reject(new Error('no')),
        },
      ]}
    >
      docs
    </Link>,
  );
  fireEvent.click(screen.getByTestId('link-actions'));
  fireEvent.click(screen.getByTestId('link-copy'));
  await waitForText(screen.getByTestId('link-copy'), 'Could not copy');
  // A way that opens and fails says nothing here: that is the shell's to tell.
  fireEvent.click(screen.getByTestId('link'));
  expect(screen.queryByTestId('link-note')).toBeNull();
});

it('is plain text with no actions, and can carry a word on what became of one', () => {
  render(
    <Link text="src/a.ts" note="Not found.">
      src/a.ts
    </Link>,
  );
  expect(screen.queryByRole('button')).toBeNull();
  expect(screen.queryByTestId('link-actions')).toBeNull();
  expect(fireEvent.contextMenu(screen.getByTestId('link'))).toBe(false);
  expect(screen.queryByTestId('link-menu')).toBeNull();
  expect(screen.getByTestId('link-note').textContent).toBe('Not found.');
});

async function waitForText(element: HTMLElement, text: string): Promise<void> {
  for (let round = 0; round < 20 && element.textContent !== text; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  expect(element.textContent).toBe(text);
}
