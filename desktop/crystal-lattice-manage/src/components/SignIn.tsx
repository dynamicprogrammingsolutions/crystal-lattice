import { useEffect, useState } from 'react';

import { api, type SignInEvent } from '../api';

export type SignInResult = 'authenticated' | 'failed' | 'canceled';

interface Props {
  /** The workspace the sign-in is for, or null for the computer. */
  workspace: string | null;
  onFinished: (result: SignInResult) => void;
}

/**
 * The bridge sign-in, followed from start to end.
 *
 * The command-line tool does the sign-in: it prints where to finish in the
 * browser and waits. Leaving the panel cancels it, as closing a terminal's
 * sign-in does.
 */
export function SignIn({ workspace, onFinished }: Props) {
  const [event, setEvent] = useState<SignInEvent | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    let unlisten: (() => void) | null = null;
    let pending = false;
    // The listener is registered before the command starts, so that nothing
    // it says is missed.
    void api
      .onBridgeSignIn((next) => {
        pending = next.state === 'pending';
        setEvent(next);
        if (next.done) {
          if (next.state === 'authenticated') {
            onFinished('authenticated');
          } else if (next.state === 'canceled') {
            onFinished('canceled');
          } else {
            onFinished('failed');
          }
        }
      })
      .then((stop) => {
        if (disposed) {
          stop();
          return;
        }
        unlisten = stop;
        void api.bridgeSignIn(workspace).catch((reason: unknown) => {
          setFailure(String(reason));
          onFinished('failed');
        });
      });
    return () => {
      disposed = true;
      unlisten?.();
      // A sign-in that was still waiting is cancelled by leaving it.
      if (pending) {
        void api.bridgeCancelSignIn();
      }
    };
    // The sign-in is started once for this panel.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspace]);

  if (failure !== null) {
    return (
      <p className="notice notice-error" role="alert">
        The sign-in could not be started. {failure}
      </p>
    );
  }
  if (event === null) {
    return (
      <p className="progress" role="status" aria-live="polite">
        <span className="spinner" aria-hidden="true" />
        Starting the sign-in…
      </p>
    );
  }
  if (event.state === 'pending') {
    return (
      <div className="sign-in" data-testid="bridge-sign-in">
        <p role="status" aria-live="polite">
          Finish the sign-in in your browser. The page asks you to approve this computer.
        </p>
        <p>
          <code>{event.url}</code>{' '}
          <button type="button" onClick={() => void open(event.url)}>
            Open browser
          </button>
        </p>
        {event.code !== null && (
          <p>
            Code <code>{event.code}</code>{' '}
            <button type="button" onClick={() => void copy(event.code)}>
              Copy code
            </button>
          </p>
        )}
        <p>
          <button type="button" onClick={() => void api.bridgeCancelSignIn()}>
            Cancel
          </button>
        </p>
      </div>
    );
  }
  return (
    <p className="progress" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      Finishing…
    </p>
  );

  async function open(url: string | null) {
    if (url === null) {
      return;
    }
    try {
      await api.openExternal(url);
    } catch (reason) {
      setFailure(String(reason));
    }
  }

  async function copy(text: string | null) {
    if (text === null) {
      return;
    }
    try {
      await api.copyText(text);
    } catch (reason) {
      setFailure(String(reason));
    }
  }
}
