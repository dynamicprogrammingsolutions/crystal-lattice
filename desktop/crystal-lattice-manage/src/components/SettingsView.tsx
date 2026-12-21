import { useState } from 'react';

import type { AppSettings, CliInfo, CliInstallSource, SetupOffer, Workspace } from '../api';
import { ToolSetup } from './ToolSetup';

interface Props {
  tool: CliInfo | null;
  offer: SetupOffer | null;
  workspaces: Workspace[];
  settings: AppSettings | null;
  onInstall: (source: CliInstallSource) => Promise<void>;
  onChooseTool: () => void;
  onCopyAddress: (name: string) => void;
  onOpenInstructions: () => void;
  onSignIn: (enabled: boolean) => void;
  onRepeatFirstRun: () => void;
  onClose: () => void;
}

/**
 * The settings: the command-line tool in use, how to connect from a phone,
 * starting at sign-in, and the first run, which can be shown again. Each part
 * is a step of the first run that the user can come back to.
 */
export function SettingsView(props: Props) {
  const [connectName, setConnectName] = useState<string | null>(null);
  const running = props.workspaces.filter(
    (workspace) => workspace.state === 'running' && workspace.address !== null,
  );
  const toConnect = running.find((workspace) => workspace.name === connectName) ?? running[0];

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

      <h3>Connect from your phone</h3>
      {toConnect === undefined ? (
        <p className="secondary">No workspace is running. Start one to connect a phone.</p>
      ) : (
        <p>
          {running.length > 1 && (
            <select
              aria-label="Workspace to connect to"
              value={toConnect.name}
              onChange={(event) => setConnectName(event.target.value)}
            >
              {running.map((workspace) => (
                <option key={workspace.name} value={workspace.name}>
                  {workspace.name}
                </option>
              ))}
            </select>
          )}{' '}
          <code>{toConnect.address}</code>{' '}
          <button type="button" onClick={() => props.onCopyAddress(toConnect.name)}>
            Copy address
          </button>{' '}
          <button type="button" className="link" onClick={props.onOpenInstructions}>
            Instructions for the mobile app
          </button>
        </p>
      )}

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
