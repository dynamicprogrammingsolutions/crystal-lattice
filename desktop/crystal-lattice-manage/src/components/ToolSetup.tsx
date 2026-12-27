import { useEffect, useState, type ReactNode } from 'react';

import {
  api,
  type CliInfo,
  type CliInstallProgress,
  type CliInstallSource,
  type SetupOffer,
} from '../api';

const MEGABYTE = 1000 * 1000;

interface Props {
  tool: CliInfo | null;
  offer: SetupOffer | null;
  /** Installs the tool from the bundled archive or by download. */
  onInstall: (source: CliInstallSource) => Promise<void>;
  /** Keeps the tool that was found. */
  onUse: () => void;
  onChoose: () => void;
}

/** One line for what is happening while the tool is installed. */
export function progressText(progress: CliInstallProgress | null): string | null {
  if (progress === null) {
    return null;
  }
  switch (progress.step) {
    case 'downloading': {
      const received = (progress.received / MEGABYTE).toFixed(1);
      const total =
        progress.total === null ? '' : ` of ${(progress.total / MEGABYTE).toFixed(1)} MB`;
      return `Downloading version ${progress.version}: ${received} MB${total}`;
    }
    case 'unpacking':
      return `Unpacking version ${progress.version}…`;
    case 'verifying':
      // The first start of a freshly unpacked tool is slow while the system
      // reads its new files; the application waits for minutes there.
      return `Checking that version ${progress.version} answers (its first start can take a minute or two)…`;
    case 'linking':
      return `Putting version ${progress.version} in place…`;
  }
}

/**
 * Finding and setting up the command-line tool, in the three cases there
 * are: found; not found and included with the installation; not found and
 * downloaded. The words of a problem are the application's.
 */
export function ToolSetup({ tool, offer, onInstall, onUse, onChoose }: Props) {
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<CliInstallProgress | null>(null);

  useEffect(() => {
    let disposed = false;
    let unlisten: (() => void) | null = null;
    void api
      .onCliInstallProgress((update) => setProgress(update))
      .then((stop) => {
        if (disposed) {
          stop();
        } else {
          unlisten = stop;
        }
      });
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, []);

  const install = async (source: CliInstallSource) => {
    setBusy(true);
    setProgress(null);
    try {
      await onInstall(source);
    } finally {
      setBusy(false);
      setProgress(null);
    }
  };

  let text: ReactNode;
  let actions: ReactNode;
  if (tool === null) {
    text = 'Looking for the Crystal Lattice command-line tool…';
    actions = null;
  } else if (tool.found) {
    text = (
      <>
        Found the Crystal Lattice command-line tool, version {tool.version ?? '(unknown)'}{' '}
        <span className="secondary" title={tool.path ?? undefined}>
          at {tool.path}
        </span>
        .
      </>
    );
    actions = (
      <>
        <button type="button" className="primary" onClick={onUse}>
          Use this
        </button>
        <button type="button" onClick={onChoose}>
          Choose another…
        </button>
      </>
    );
  } else if (offer?.bundled) {
    text = 'It was included with this installation; nothing is downloaded.';
    actions = (
      <button
        type="button"
        className="primary"
        disabled={busy}
        onClick={() => void install('bundled')}
      >
        Install
      </button>
    );
  } else {
    text = 'About 110 MB is downloaded.';
    actions = (
      <>
        <button
          type="button"
          className="primary"
          disabled={busy}
          onClick={() => void install('download')}
        >
          Install
        </button>
        <button type="button" disabled={busy} onClick={onChoose}>
          Choose an existing installation…
        </button>
      </>
    );
  }
  const installing = progressText(progress);

  return (
    <div className="tool-setup">
      {tool?.found === false && tool.problem !== null && (
        <p className="secondary">{tool.problem}</p>
      )}
      <p>{text}</p>
      {installing !== null && (
        <p className="secondary" role="status">
          {installing}
        </p>
      )}
      <div className="dialog-actions">{actions}</div>
    </div>
  );
}
