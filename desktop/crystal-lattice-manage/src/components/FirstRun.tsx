import { useState } from 'react';

import type { AppSettings, CliInfo, CliInstallSource, SetupOffer, Workspace } from '../api';
import { ToolSetup } from './ToolSetup';

const STEPS = ['welcome', 'tool', 'workspace', 'connect', 'sign-in'] as const;
type Step = (typeof STEPS)[number];

interface Props {
  tool: CliInfo | null;
  offer: SetupOffer | null;
  workspaces: Workspace[];
  /** The workspace whose installation the application is waiting for. */
  installing: { folder: string; name: string } | null;
  settings: AppSettings | null;
  onInstall: (source: CliInstallSource) => Promise<void>;
  onUseTool: () => void;
  onChooseTool: () => void;
  /** Opens the add-workspace dialog on a folder the user chose. */
  onPickFolder: () => void;
  onCopyAddress: (name: string) => void;
  onOpenInstructions: () => void;
  onSignIn: (enabled: boolean) => void;
  /** Completes or skips the first run. */
  onFinish: () => void;
}

/**
 * The first run: five steps, each of which can be left, and each of which is
 * reachable again from the window's settings.
 */
export function FirstRun(props: Props) {
  const [step, setStep] = useState<Step>('welcome');
  // What the user chose for starting at sign-in in this run. Before that,
  // the setting is offered, and the preset's default: the setting alone
  // cannot say "not decided yet".
  const [signInChosen, setSignInChosen] = useState<boolean | null>(null);
  const index = STEPS.indexOf(step);
  const signIn =
    signInChosen ??
    ((props.settings?.startAtSignIn ?? false) || (props.settings?.startAtSignInDefault ?? false));

  const next = () => setStep(STEPS[Math.min(index + 1, STEPS.length - 1)]);
  const back = () => setStep(STEPS[Math.max(index - 1, 0)]);

  let title: string;
  let body;
  switch (step) {
    case 'welcome':
      title = 'Welcome';
      body = (
        <p>
          Crystal Lattice Manage keeps a server running for each of your workspaces. It starts when
          you sign in and restarts after a crash.
        </p>
      );
      break;
    case 'tool':
      title = 'Command-line tool';
      body = (
        <ToolSetup
          tool={props.tool}
          offer={props.offer}
          onInstall={props.onInstall}
          onUse={() => {
            props.onUseTool();
            next();
          }}
          onChoose={props.onChooseTool}
        />
      );
      break;
    case 'workspace':
      title = 'First workspace';
      body = (
        <>
          <p>Choose a folder to run as your first workspace.</p>
          {props.installing !== null && (
            <p role="status">
              {props.workspaces.find((workspace) => workspace.name === props.installing?.name)
                ?.text ?? `Installing the service for ${props.installing.name}…`}
            </p>
          )}
          {props.workspaces.length > 0 && (
            <ul className="plain">
              {props.workspaces.map((workspace) => (
                <li key={workspace.name}>
                  {workspace.name} <span className="secondary">{workspace.text}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="dialog-actions">
            <button type="button" className="primary" onClick={props.onPickFolder}>
              Choose folder
            </button>
          </div>
        </>
      );
      break;
    case 'connect': {
      title = 'How to connect';
      const running = props.workspaces.find(
        (workspace) => workspace.state === 'running' && workspace.address !== null,
      );
      body = (
        <>
          {running === undefined ? (
            <p>No workspace is running yet. You can connect a phone once one is.</p>
          ) : (
            <>
              <p>Connect from your phone</p>
              <p>
                <code>{running.address}</code>{' '}
                <button type="button" onClick={() => props.onCopyAddress(running.name)}>
                  Copy address
                </button>
              </p>
            </>
          )}
          <p className="secondary">
            In Crystal Lattice Control, add a connection with this address. The instructions open in
            your browser.
          </p>
          <div className="dialog-actions">
            <button type="button" onClick={props.onOpenInstructions}>
              Instructions for the mobile app
            </button>
          </div>
        </>
      );
      break;
    }
    case 'sign-in':
      title = 'Start at sign-in';
      body = (
        <p className="check">
          <label>
            <input
              type="checkbox"
              checked={signIn}
              onChange={(event) => {
                setSignInChosen(event.target.checked);
                props.onSignIn(event.target.checked);
              }}
            />{' '}
            Start Crystal Lattice Manage when I sign in
          </label>
        </p>
      );
      break;
  }

  const last = index === STEPS.length - 1;

  return (
    <section className="first-run" aria-labelledby="first-run-title">
      <header className="first-run-header">
        <h2 id="first-run-title">Crystal Lattice Manage</h2>
        <p className="secondary">
          Step {index + 1} of {STEPS.length}: {title}
        </p>
      </header>
      <div className="first-run-body">{body}</div>
      <footer className="dialog-actions">
        {index > 0 && (
          <button type="button" onClick={back}>
            Back
          </button>
        )}
        {!last && (
          <button type="button" className="link" onClick={props.onFinish}>
            Skip the first run
          </button>
        )}
        {step === 'welcome' ? (
          <button type="button" className="primary" onClick={next}>
            Get started
          </button>
        ) : last ? (
          <button type="button" className="primary" onClick={props.onFinish}>
            Finish
          </button>
        ) : (
          <button type="button" className="primary" onClick={next}>
            Next
          </button>
        )}
      </footer>
    </section>
  );
}
