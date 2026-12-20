import * as React from 'react';
import { Popover as PopoverPrimitive } from '@base-ui/react/popover';
import { cn } from 'cn';

/**
 * A popover: a small surface that opens next to the control that triggers it
 * and leaves the rest of the page in place. Unlike a dialog it has no
 * backdrop and takes no focus hostage; it closes on Escape, on a press
 * outside, and when its trigger is pressed again.
 */

function Popover({ ...props }: PopoverPrimitive.Root.Props) {
  return <PopoverPrimitive.Root data-slot="popover" {...props} />;
}

/** The control that opens the popover. Give it through `render`, so that it keeps its own element. */
function PopoverTrigger({ ...props }: PopoverPrimitive.Trigger.Props) {
  return <PopoverPrimitive.Trigger data-slot="popover-trigger" {...props} />;
}

function PopoverContent({
  className,
  children,
  sideOffset = 6,
  align = 'end',
  anchor,
  ...props
}: PopoverPrimitive.Popup.Props & {
  /** The gap between the trigger and the popover, in CSS pixels. */
  sideOffset?: number;
  /**
   * The element the popover opens next to, when it is not the trigger: the
   * control that asked for it. Without it, the popover's own trigger is the anchor.
   */
  anchor?: PopoverPrimitive.Positioner.Props['anchor'];
  /** Which edges of the trigger and the popover line up. The default keeps it inside a narrow panel. */
  align?: PopoverPrimitive.Positioner.Props['align'];
}) {
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Positioner
        sideOffset={sideOffset}
        align={align}
        anchor={anchor}
        className="z-50"
      >
        <PopoverPrimitive.Popup
          data-slot="popover-content"
          className={cn(
            'max-w-[calc(100vw-1rem)] rounded-lg border border-(--cl-border) bg-(--cl-surface) p-(--cl-box-padding) text-(--cl-text) shadow-md outline-none',
            className,
          )}
          {...props}
        >
          {children}
        </PopoverPrimitive.Popup>
      </PopoverPrimitive.Positioner>
    </PopoverPrimitive.Portal>
  );
}

function PopoverTitle({ className, ...props }: PopoverPrimitive.Title.Props) {
  return (
    <PopoverPrimitive.Title
      data-slot="popover-title"
      className={cn('font-heading text-cl-normal leading-none font-medium', className)}
      {...props}
    />
  );
}

function PopoverDescription({ className, ...props }: PopoverPrimitive.Description.Props) {
  return (
    <PopoverPrimitive.Description
      data-slot="popover-description"
      className={cn('text-cl-secondary text-(--cl-text-secondary)', className)}
      {...props}
    />
  );
}

function PopoverClose({ ...props }: PopoverPrimitive.Close.Props) {
  return <PopoverPrimitive.Close data-slot="popover-close" {...props} />;
}

export { Popover, PopoverClose, PopoverContent, PopoverDescription, PopoverTitle, PopoverTrigger };
