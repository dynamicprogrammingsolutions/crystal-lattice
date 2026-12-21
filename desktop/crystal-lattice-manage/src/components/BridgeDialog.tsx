import { useState } from 'react';

import { api, type ActionOutcome, type BridgeOverview } from '../api';

interface Props {
  open: boolean;
  overview: BridgeOverview | null;
  /** How many workspaces use the bridge; they keep the old address until they restart. */
  usingBridge: number;
  onClose: () => void;
  onSaved: (overview: BridgeOverview) => void;
  onSignIn: () => void;
}

interface Saved {
  overview: BridgeOverview;
  signIn: string | null;
}

/**
 * Sets or changes the bridge address of this computer.
 *
 * The address is checked before it is saved: a bridge must answer there, and
 * what it says about signing in is shown. The address is never filled in on
 * its own; "Use default" puts the demonstration bridge's address in the
 * field, and only then.
 */
export function BridgeDialog({ open, overview, usingBridge, onClose, onSaved, onSignIn }: Props) {
  const [address, setAddress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [restartMessage, setRestartMessage] = useState<string | null>(null);

  if (!open) {
    return null;
  }
  const value = address ?? overview?.url ?? '';

  const putDefault = async () => {
    setWorking(true);
    setError(null);
    try {
      setAddress(await api.bridgeDefaultAddress());
    } catch (reason) {
      setError(String(reason));
    } finally {
      setWorking(false);
    }
  };

  const save = async () => {
    const typed = value.trim();
    if (typed === '') {
      setError('Type a bridge address, or choose Use default.');
      return;
    }
    setWorking(true);
    setError(null);
    try {
      const check = await api.bridgeCheck(typed);
      if (!check.reachable) {
        setError(check.error ?? 'No bridge answered at this address.');
        return;
      }
      const next = await api.bridgeSetAddress(check.url);
      setSaved({ overview: next, signIn: check.signIn });
      onSaved(next);
    } catch (reason) {
      setError(String(reason));
    } finally {
      setWorking(false);
    }
  };

  const restart = async () => {
    setWorking(true);
    setError(null);
    try {
      const result: ActionOutcome = await api.restartBridgeWorkspaces();
      setRestartMessage(result.message);
    } catch (reason) {
      setError(String(reason));
    } finally {
      setWorking(false);
    }
  };

  return (
    <div className="dialog-backdrop">
      <form
        className="dialog"
        role="dialog"
        aria-labelledby="bridge-title"
        onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}
      >
        <h2 id="bridge-title">Bridge</h2>
        {saved === null ? (
          <>
            <p className="secondary">
              One bridge serves this computer. Workspaces you mark for it are reachable from
              anywhere through it.
            </p>
            <div className="field">
              <label htmlFor="bridge-address">Bridge address</label>
              <input
                id="bridge-address"
                value={value}
                onChange={(event) => setAddress(event.target.value)}
                placeholder="bridgedemo.crystallattice.dev"
                readOnly={working}
              />
              <button type="button" onClick={() => void putDefault()} disabled={working}>
                Use default
              </button>
            </div>
            {error !== null && (
              <p className="notice notice-error" role="alert">
                {error}
              </p>
            )}
            <div className="dialog-actions">
              {overview?.configured === true && (
                <button
                  type="button"
                  onClick={() => {
                    void api
                      .bridgeClearAddress()
                      .then(onSaved)
                      .catch((reason: unknown) => setError(String(reason)));
                  }}
                  disabled={working}
                >
                  Remove
                </button>
              )}
              <button type="button" onClick={onClose} disabled={working}>
                Cancel
              </button>
              <button type="submit" className="primary" disabled={working || value.trim() === ''}>
                Save
              </button>
            </div>
          </>
        ) : (
          <>
            <p role="status">
              Saved. This bridge signs people in with {saved.signIn ?? 'an unknown method'}.
            </p>
            {usingBridge > 0 && (
              <p className="secondary">
                {usingBridge} workspace{usingBridge === 1 ? ' that uses' : 's that use'} the bridge
                keep the old address until {usingBridge === 1 ? 'it' : 'they'} restart.
              </p>
            )}
            {restartMessage !== null && (
              <p className="secondary" role="status">
                {restartMessage}
              </p>
            )}
            {error !== null && (
              <p className="notice notice-error" role="alert">
                {error}
              </p>
            )}
            <div className="dialog-actions">
              {saved.overview.signIn !== 'authenticated' && (
                <button type="button" onClick={onSignIn} disabled={working}>
                  Sign in
                </button>
              )}
              {usingBridge > 0 && (
                <button type="button" onClick={() => void restart()} disabled={working}>
                  Restart {usingBridge === 1 ? 'the workspace' : `${usingBridge} workspaces`} that{' '}
                  {usingBridge === 1 ? 'uses' : 'use'} the bridge
                </button>
              )}
              <button type="button" className="primary" onClick={onClose} disabled={working}>
                Done
              </button>
            </div>
          </>
        )}
      </form>
    </div>
  );
}
