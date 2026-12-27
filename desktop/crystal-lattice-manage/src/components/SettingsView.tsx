import { useState } from 'react';

import type {
  AppSettings,
  BridgeOverview,
  CliInfo,
  CliInstallSource,
  SetupOffer,
  Workspace,
} from '../api';
import { BridgeLine } from './BridgeLine';
import { ToolSetup } from './ToolSetup';

interface Props {
  tool: CliInfo | null;
  offer: SetupOffer | null;
  workspaces: Workspace[];
  settings: AppSettings | null;
  bridge: BridgeOverview | null;
  onInstall: (source: CliInstallSource) => Promise<void>;
  onChooseTool: () => void;
  /** Shows the ways to connect to a workspace. */
  onConnect: (name: string) => void;
  onOpenInstructions: () => void;
  onSignIn: (enabled: boolean) => void;
  onDockIcon: (enabled: boolean) => void;
  onSetUpBridge: () => void;
  onChangeBridge: () => void;
  onSignInToBridge: () => void;
  onRepeatFirstRun: () => void;
  onClose: () => void;
}

/**
 * The settings: the command-line tool in use, connecting from another device,
 * the bridge, starting at sign-in, and the first run, which can be shown
 * again. Each part is a step of the first run that the user can come back to.
 */
export function SettingsView(props: Props) {
  const [connectName, setConnectName] = useState<string | null>(null);
  const toConnect =
    props.workspaces.find((workspace) => workspace.name === connectName) ?? props.workspaces[0];

  return (
    <section className="settings" aria-labelledby="settings-title">
      <header className="dialog-actions">
        <h2 id="settings-title">Settings</h2>
        <button type="button" onClick={props.onClose}>
          Back
        </button>
      </header>

      <h3>Command-line tool</h3>
      <ToolSetup
        tool={props.tool}
        offer={props.offer}
        onInstall={props.onInstall}
        onUse={props.onClose}
        onChoose={props.onChooseTool}
      />

      <h3>Connect from another device</h3>
      {toConnect === undefined ? (
        <p className="secondary">
          No workspace yet. Add one to connect a phone or the desktop application to it.
        </p>
      ) : (
        <p>
          {props.workspaces.length > 1 && (
            <select
              aria-label="Workspace to connect to"
              value={toConnect.name}
              onChange={(event) => setConnectName(event.target.value)}
            >
              {props.workspaces.map((workspace) => (
                <option key={workspace.name} value={workspace.name}>
                  {workspace.name}
                </option>
              ))}
            </select>
          )}{' '}
          <button type="button" onClick={() => props.onConnect(toConnect.name)}>
            Connect…
          </button>{' '}
          <button type="button" className="link" onClick={props.onOpenInstructions}>
            Instructions for Crystal Lattice Control
          </button>
        </p>
      )}

      <h3>Bridge</h3>
      <BridgeLine
        overview={props.bridge}
        toolFound={props.tool?.found ?? false}
        busy={false}
        onSetUp={props.onSetUpBridge}
        onChange={props.onChangeBridge}
        onSignIn={props.onSignInToBridge}
      />
      <p className="secondary">A workspace uses the bridge from its "Connect…" panel.</p>

      <h3>Start at sign-in</h3>
      <p className="check">
        <label>
          <input
            type="checkbox"
            checked={props.settings?.startAtSignIn ?? false}
            onChange={(event) => props.onSignIn(event.target.checked)}
          />{' '}
          Start Crystal Lattice Manage when I sign in
        </label>
      </p>

      {props.settings?.dockIconFollowsSetting ? (
        <>
          <h3>Dock icon</h3>
          <p className="secondary">
            Crystal Lattice Manage lives in the menu bar. An icon in the Dock gives it a place among
            the applications and a menu bar of its own.
          </p>
          <p className="check">
            <label>
              <input
                type="checkbox"
                checked={props.settings.dockIcon}
                onChange={(event) => props.onDockIcon(event.target.checked)}
              />{' '}
              Show Crystal Lattice Manage in the Dock
            </label>
          </p>
        </>
      ) : null}

      <h3>First run</h3>
      <p className="secondary">
        The steps of the first run can be shown again.
        <br />
        <button type="button" onClick={props.onRepeatFirstRun}>
          Show the first run again
        </button>
      </p>
    </section>
  );
}
