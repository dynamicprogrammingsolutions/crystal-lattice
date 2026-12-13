import { useCallback, useLayoutEffect, useRef, useState, type RefObject } from 'react';

/** How far from the bottom, in pixels, still counts as following the latest content. */
const NEAR_BOTTOM_PX = 80;

export interface FollowTailResult {
  /** Attach to the scroll container. */
  scrollRef: RefObject<HTMLDivElement | null>;
  /** True while the view is at the bottom and therefore follows new content. */
  pinned: boolean;
  /** Attach to the container's `scroll` event. */
  onScroll: () => void;
  /** Scrolls to the latest content and resumes following it. */
  scrollToBottom: () => void;
}

interface PinState {
  /** The transcript the state belongs to. */
  resetKey: string | null | undefined;
  pinned: boolean;
}

/**
 * Keeps a scroll container at its bottom while content grows, but only while
 * the user has not scrolled away.
 *
 * `contentKey` changes whenever the content grows. `resetKey` identifies the
 * transcript, so a new one starts pinned to the bottom whatever the user did
 * in the previous one.
 */
export function useFollowTail(
  contentKey: string | number,
  resetKey?: string | null,
): FollowTailResult {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [pinState, setPinState] = useState<PinState>({ resetKey, pinned: true });

  // A transcript that has not recorded a scroll yet is pinned, so state from an
  // earlier transcript never leaks into this one.
  const pinned = pinState.resetKey === resetKey ? pinState.pinned : true;
  const pinnedRef = useRef(pinned);
  const resetKeyRef = useRef(resetKey);

  // Keep the refs usable from event handlers and layout effects, never from render.
  useLayoutEffect(() => {
    pinnedRef.current = pinned;
    resetKeyRef.current = resetKey;
  });

  const recordPin = useCallback((next: boolean) => {
    const key = resetKeyRef.current;
    setPinState((previous) =>
      previous.resetKey === key && previous.pinned === next
        ? previous
        : { resetKey: key, pinned: next },
    );
  }, []);

  const measure = useCallback(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    const distanceToBottom = element.scrollHeight - element.scrollTop - element.clientHeight;
    pinnedRef.current = distanceToBottom <= NEAR_BOTTOM_PX;
    recordPin(pinnedRef.current);
  }, [recordPin]);

  const scrollToBottom = useCallback(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    element.scrollTop = element.scrollHeight;
    pinnedRef.current = true;
    recordPin(true);
  }, [recordPin]);

  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element || !pinnedRef.current) {
      return;
    }
    element.scrollTop = element.scrollHeight;
  }, [contentKey]);

  return { scrollRef, pinned, onScroll: measure, scrollToBottom };
}
