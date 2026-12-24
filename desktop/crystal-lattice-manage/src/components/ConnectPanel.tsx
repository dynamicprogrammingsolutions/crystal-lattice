import { useState } from 'react';

import type { BridgeOverview, ReinstallRequest, Workspace } from '../api';

interface Props {
  workspace: Workspace;
  /** The bridge of this computer. */
  bridge: BridgeOverview | null;
  busy: boolean;
  onCopy: (text: string) => void;
  /** Each of these restarts the workspace's server; the application asks first. */
  onAllowNetwork: () => void;
  onAdvertise: () => void;
  onUseBridge: () => void;
  onSignIn: () => void;
  onSetUpBridge: () => void;
  onStart: () => void;
  onSaveNames: (request: ReinstallRequest) => void;
  onOpenInstructions: () => void;
  onBack?: () => void;
}

/** One way of connecting: ready, or off with the reason and how to turn it on. */
interface Way {
  key: 'computer' | 'address' | 'discovery' | 'bridge';
  title: string;
  ready: boolean;
  text: string;
  /** A second sentence that qualifies the first. */
  note?: string;
  /** An address to copy, when the way has one. */
  address?: string;
  /** What turns the way on, when it is off. */
  actionLabel?: string;
  action?: () => void;
}

/**
 * The ways a client can reach a workspace's server.
 *
 * The address on this computer is for Crystal Lattice Control Desktop. A
 * phone uses the address on this network, automatic discovery
 * (experimental), or the bridge, which works from anywhere. A way that is
 * off says why, and offers the one action that turns it on.
 */
export function ConnectPanel(props: Props) {
  const { workspace, bridge, busy } = props;
  const reach = workspace.reach;
  const running = workspace.state === 'running';
  const name = workspace.name;
  const [discoveryName, setDiscoveryName] = useState(reach.bonjourName ?? '');
  const [bridgeName, setBridgeName] = useState(reach.bridgeName ?? '');

  const ways = [
    {
      key: 'computer',
      title: 'On this computer',
      ready: reach.localUrl !== null,
      text: 'For Crystal Lattice Control Desktop on this computer. A phone cannot use this address.',
      address: reach.localUrl ?? undefined,
      actionLabel: 'Copy address',
      action: () => props.onCopy(reach.localUrl ?? ''),
    },
    networkWay(),
    discoveryWay(),
    bridgeWay(),
  ] as Way[];

  return (
    <section className="connect" aria-labelledby="connect-title" data-testid="connect-panel">
      <header className="connect-header">
        <h2 id="connect-title">Connect to {name}</h2>
        {!running && (
          <p className="secondary">
            The server is not running. Start it, or read what it will offer.
          </p>
        )}
        {props.onBack !== undefined && (
          <button type="button" onClick={props.onBack}>
            Back
          </button>
        )}
      </header>
      <div className="ways">
        {ways.map((way) => (
          <section key={way.key} className={`way ${way.ready ? 'way-ready' : 'way-off'}`}>
            <h3>{way.title}</h3>
            <p>{way.text}</p>
            {way.note !== undefined && <p className="secondary">{way.note}</p>}
            {way.address !== undefined && <code>{way.address}</code>}{' '}
            {way.actionLabel !== undefined && way.action !== undefined && (
              <button type="button" onClick={way.action} disabled={busy}>
                {way.actionLabel}
              </button>
            )}
          </section>
        ))}
      </div>
      <div className="connect-footer">
        <p>
          {!running && (
            <button type="button" onClick={props.onStart} disabled={busy}>
              Start
            </button>
          )}{' '}
          <button type="button" onClick={props.onOpenInstructions}>
            Instructions for Crystal Lattice Control
          </button>
        </p>
        <details className="advanced">
          <summary>Advanced</summary>
          <p className="secondary">
            Leave a name empty to use the workspace's own name, “{name}”. Saving restarts the
            server.
          </p>
          <div className="field">
            <label htmlFor="connect-discovery-name">Name in automatic discovery</label>
            <input
              id="connect-discovery-name"
              value={discoveryName}
              onChange={(event) => setDiscoveryName(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="connect-bridge-name">Name at the bridge</label>
            <input
              id="connect-bridge-name"
              value={bridgeName}
              onChange={(event) => setBridgeName(event.target.value)}
            />
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              props.onSaveNames({
                network: null,
                bonjour: null,
                bridge: null,
                bonjourServiceName: discoveryName.trim(),
                bridgeDisplayName: bridgeName.trim(),
                port: null,
              })
            }
          >
            Save names
          </button>
        </details>
      </div>
    </section>
  );

  function networkWay(): Way {
    const title = 'On this network, by address';
    if (reach.network && reach.networkUrl !== null) {
      return {
        key: 'address',
        title,
        ready: true,
        text: 'For a phone on the same network. In Crystal Lattice Control, choose New connection and enter this address.',
        address: reach.networkUrl,
        actionLabel: 'Copy address',
        action: () => props.onCopy(reach.networkUrl ?? ''),
      };
    }
    return reach.network
      ? {
          key: 'address',
          title,
          ready: false,
          text: 'The server listens on this network, but no address of this computer was found.',
        }
      : {
          key: 'address',
          title,
          ready: false,
          text: 'This workspace listens on this computer only.',
          note: 'The server restarts when it starts listening on the network.',
          actionLabel: 'Allow other devices…',
          action: props.onAllowNetwork,
        };
  }

  function discoveryWay(): Way {
    const title = 'On this network, automatic discovery (experimental)';
    if (reach.bonjour) {
      return {
        key: 'discovery',
        title,
        ready: true,
        text: `For a phone on the same network. In Crystal Lattice Control, choose New connection → Automatic discovery, then “${reach.bonjourName ?? name}”.`,
        note:
          reach.bonjourRegistered === false
            ? 'The server could not register the name on this network yet.'
            : undefined,
      };
    }
    return {
      key: 'discovery',
      title,
      ready: false,
      text: 'This workspace is not advertised.',
      note: 'The server restarts when it starts advertising.',
      actionLabel: 'Advertise… (experimental)',
      action: props.onAdvertise,
    };
  }

  /** The bridge: not set up, not used by this workspace, waiting for a sign-in, or ready. */
  function bridgeWay(): Way {
    const title = 'From anywhere, through a bridge';
    if (bridge === null) {
      return {
        key: 'bridge',
        title,
        ready: false,
        text: 'Looking for the bridge of this computer…',
      };
    }
    const host = bridge.host ?? '';
    if (!bridge.configured) {
      return {
        key: 'bridge',
        title,
        ready: false,
        text: 'No bridge is set up for this computer.',
        actionLabel: 'Set up a bridge…',
        action: props.onSetUpBridge,
      };
    }
    if (!reach.bridgeEnabled) {
      return {
        key: 'bridge',
        title,
        ready: false,
        text: `This workspace does not use the bridge ${host}.`,
        note: 'The server restarts when it starts using it.',
        actionLabel: 'Use the bridge',
        action: props.onUseBridge,
      };
    }
    switch (reach.bridgeState) {
      case 'connected':
        return {
          key: 'bridge',
          title,
          ready: true,
          text: `Connected as “${reach.bridgeName ?? name}”. In Crystal Lattice Control, choose New connection → Bridge Service → ${host}, sign in, and pick it.`,
        };
      case 'sign_in_required':
        return {
          key: 'bridge',
          title,
          ready: false,
          text:
            bridge.signIn === 'authenticated'
              ? 'This workspace keeps a sign-in of its own, which it is waiting for.'
              : `This computer is not signed in to ${host}.`,
          actionLabel: 'Sign in…',
          action: props.onSignIn,
        };
      case 'not_configured':
        return {
          key: 'bridge',
          title,
          ready: false,
          text: 'No bridge address was found for this workspace.',
          actionLabel: 'Set up a bridge…',
          action: props.onSetUpBridge,
        };
      case 'connecting':
        return { key: 'bridge', title, ready: false, text: 'Connecting to the bridge…' };
      default:
        return {
          key: 'bridge',
          title,
          ready: false,
          text: 'The bridge is not connected right now. The server keeps trying.',
          note:
            reach.bridgeState === 'error'
              ? 'The bridge refused this server; its log says why.'
              : undefined,
        };
    }
  }
}
