import { useRef, useState } from 'react';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Button } from './button';
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from './popover';

afterEach(cleanup);

function Host({ anchor: externalAnchor }: { anchor?: 'separate' }) {
  const [open, setOpen] = useState(false);
  const separate = useRef<HTMLButtonElement>(null);
  const pressedBehind = vi.fn();
  return (
    <div>
      <button
        type="button"
        data-testid="behind"
        onClick={externalAnchor === 'separate' ? () => setOpen(true) : pressedBehind}
      >
        behind
      </button>
      <div data-testid="outside">outside</div>
      {externalAnchor === 'separate' ? (
        <>
          <Button ref={separate} type="button" data-testid="ask">
            ask
          </Button>
          <Popover open={open} onOpenChange={setOpen}>
            <PopoverContent data-testid="content" anchor={separate}>
              <PopoverTitle>A choice</PopoverTitle>
              <button type="button" data-testid="inside">
                inside
              </button>
            </PopoverContent>
          </Popover>
        </>
      ) : (
        <Popover open={open} onOpenChange={setOpen}>
          <PopoverTrigger
            render={
              <Button type="button" data-testid="open">
                open
              </Button>
            }
          />
          <PopoverContent data-testid="content">
            <PopoverTitle>A setting</PopoverTitle>
            <button type="button" data-testid="inside">
              inside
            </button>
          </PopoverContent>
        </Popover>
      )}
    </div>
  );
}

describe('Popover', () => {
  it('is closed until its control is pressed, and says so on the control', () => {
    render(<Host />);
    expect(screen.queryByTestId('content')).toBeNull();
    const trigger = screen.getByTestId('open');
    expect(trigger.getAttribute('aria-expanded')).toBe('false');

    fireEvent.click(trigger);

    const content = screen.getByTestId('content');
    expect(trigger.getAttribute('aria-expanded')).toBe('true');
    expect(trigger.getAttribute('aria-controls')).toBe(content.id);
    expect(content.getAttribute('role')).toBe('dialog');
  });

  it('closes on Escape, and when its control is pressed again', () => {
    render(<Host />);
    fireEvent.click(screen.getByTestId('open'));
    expect(screen.getByTestId('content')).toBeTruthy();

    fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape' });
    expect(screen.queryByTestId('content')).toBeNull();

    fireEvent.click(screen.getByTestId('open'));
    expect(screen.getByTestId('content')).toBeTruthy();
    fireEvent.click(screen.getByTestId('open'));
    expect(screen.queryByTestId('content')).toBeNull();
  });

  it('is not a modal: nothing covers the page, a control behind it still works, and a press outside closes it', () => {
    render(<Host />);
    fireEvent.click(screen.getByTestId('open'));
    const content = screen.getByTestId('content');
    expect(content.getAttribute('aria-modal')).toBeNull();
    expect(document.querySelector('[data-slot="dialog-overlay"]')).toBeNull();
    // The page behind is neither hidden nor made inert.
    expect(screen.getByTestId('behind').closest('[aria-hidden="true"]')).toBeNull();
    expect(
      screen.getByTestId('behind').closest('[data-base-ui-inert]')?.hasAttribute('inert'),
    ).toBeFalsy();

    fireEvent.click(screen.getByTestId('behind'));
    expect(screen.getByTestId('behind')).toBeTruthy();

    fireEvent.pointerDown(screen.getByTestId('outside'));
    fireEvent.click(screen.getByTestId('outside'));
    expect(screen.queryByTestId('content')).toBeNull();
  });

  it('opens without a trigger of its own, for a control given as its anchor', () => {
    render(<Host anchor="separate" />);
    expect(screen.queryByTestId('content')).toBeNull();

    fireEvent.click(screen.getByTestId('behind'));

    const content = screen.getByTestId('content');
    expect(content.getAttribute('role')).toBe('dialog');
    // It is placed by a positioner, which receives the control as its anchor.
    // Where it lands is a question of layout, which this environment has none
    // of; the end-to-end tests measure it in a real page.
    expect(content.parentElement).not.toBe(document.body);
    expect(screen.getByTestId('ask').getAttribute('aria-expanded')).toBeNull();
  });
});
