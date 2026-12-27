import type { BridgeOverview } from '../api';

interface Props {
  overview: BridgeOverview | null;
  toolFound: boolean;
  busy: boolean;
  onSetUp: () => void;
  onChange: () => void;
  onSignIn: () => void;
}

/**
 * The line about the bridge on the main window: whether an address is set,
 * and whether this computer is signed in. One bridge serves the computer; its
 * address is in the user's configuration.
 */
export function BridgeLine({ overview, toolFound, busy, onSetUp, onChange, onSignIn }: Props) {
  if (!toolFound) {
    return (
      <p className="tool" data-testid="bridge-line">
        Bridge: the command-line tool was not found
      </p>
    );
  }
  if (overview === null) {
    return (
      <p className="tool" data-testid="bridge-line">
        Bridge: looking…
      </p>
    );
  }
  const host = overview.host ?? overview.url ?? '';
  let text: string;
  let buttons: React.ReactNode;
  if (!overview.configured) {
    text = 'Bridge: not set up';
    buttons = (
      <button type="button" className="link" onClick={onSetUp} disabled={busy}>
        Set up a bridge…
      </button>
    );
  } else if (overview.signIn === 'authenticated') {
    text = `Bridge: ${host}, signed in`;
    buttons = (
      <button type="button" className="link" onClick={onChange} disabled={busy}>
        Change bridge…
      </button>
    );
  } else if (overview.signIn === 'pending') {
    text = `Bridge: ${host}, sign-in in progress`;
    buttons = (
      <button type="button" className="link" onClick={onChange} disabled={busy}>
        Change bridge…
      </button>
    );
  } else {
    text =
      overview.signIn === 'temporarily_unavailable'
        ? `Bridge: ${host}, sign-in server temporarily unavailable`
        : `Bridge: ${host}, not signed in`;
    buttons = (
      <>
        <button type="button" className="link" onClick={onSignIn} disabled={busy}>
          Sign in to the bridge…
        </button>
        <button type="button" className="link" onClick={onChange} disabled={busy}>
          Change bridge…
        </button>
      </>
    );
  }
  return (
    <p className="tool" data-testid="bridge-line" title={overview.problem ?? undefined}>
      {text}
      {overview.problem !== null && overview.configured && (
        <span className="secondary"> (the sign-in state could not be read)</span>
      )}
      {buttons}
    </p>
  );
}
