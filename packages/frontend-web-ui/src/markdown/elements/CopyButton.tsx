import { useEffect, useState } from 'react';

export type CopyText = (text: string) => Promise<void>;

/** Puts text on the clipboard with what the page itself has. */
export const copyWithThePage: CopyText = async (text) => {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch {
      // A page that may not use the clipboard falls back to the old way below.
    }
  }
  const field = document.createElement('textarea');
  field.value = text;
  field.setAttribute('readonly', '');
  field.style.position = 'fixed';
  field.style.opacity = '0';
  document.body.appendChild(field);
  field.select();
  const copied = document.execCommand('copy');
  field.remove();
  if (!copied) {
    throw new Error('The text could not be copied.');
  }
};

export type CopyState = 'idle' | 'copied' | 'failed';

/** Copies text with a given way, and says for a moment how that went. */
export function useCopy(copy: CopyText = copyWithThePage) {
  const [state, setState] = useState<CopyState>('idle');
  useEffect(() => {
    if (state === 'idle') {
      return;
    }
    const timer = setTimeout(() => setState('idle'), 1500);
    return () => clearTimeout(timer);
  }, [state]);
  const copyText = async (text: string): Promise<void> => {
    try {
      await copy(text);
      setState('copied');
    } catch {
      setState('failed');
    }
  };
  return { state, copyText };
}

export const COPY_STATE_TEXT: Record<CopyState, string> = {
  idle: 'Copy',
  copied: 'Copied',
  failed: 'Could not copy',
};

export function CopyButton({
  text,
  copy,
  testId = 'code-copy',
}: {
  text: string;
  /** The way to the clipboard. The page's own is used without it. */
  copy?: CopyText;
  testId?: string;
}) {
  const { state, copyText: copyIt } = useCopy(copy);
  return (
    <button
      type="button"
      className="cl-code-copy"
      data-testid={testId}
      aria-label="Copy code"
      onClick={() => void copyIt(text)}
    >
      {COPY_STATE_TEXT[state]}
    </button>
  );
}
