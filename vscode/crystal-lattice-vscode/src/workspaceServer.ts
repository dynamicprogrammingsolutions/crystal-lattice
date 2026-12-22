import { promises as fs } from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';

/** A server that runs for the workspace, as the page is told. */
export interface WorkspaceServer {
  host: string;
  port: number;
}

/** What the server answers when it is up: the first is this repository's, the second the management work's. */
export const PROBE_PATHS = ['/api/hello', '/api/health'] as const;
const PROBE_TIMEOUT_MS = 1500;

function validPort(value: unknown): number | null {
  return typeof value === 'number' && Number.isInteger(value) && value > 0 && value < 65536
    ? value
    : null;
}

/** The parsed file, or undefined when it cannot be read or is not JSON. */
async function readJson(file: string): Promise<unknown> {
  try {
    return JSON.parse(await fs.readFile(file, 'utf8'));
  } catch {
    return undefined;
  }
}

/**
 * The port configured for a folder, the way the command line resolves it:
 * the folder's own `.crystal/profile.json`, then the user's
 * `~/.crystal/projects.json`, whose `projects` are keyed by the folder's
 * resolved path.
 */
export async function configuredPort(
  folder: string,
  home: string = os.homedir(),
): Promise<number | null> {
  const local = (await readJson(path.join(folder, '.crystal', 'profile.json'))) as
    { port?: unknown } | undefined;
  const fromLocal = validPort(local?.port);
  if (fromLocal !== null) {
    return fromLocal;
  }
  const user = (await readJson(path.join(home, '.crystal', 'projects.json'))) as
    { projects?: Record<string, { port?: unknown } | unknown> } | undefined;
  const projects = user?.projects;
  if (projects === undefined || typeof projects !== 'object' || projects === null) {
    return null;
  }
  for (const key of await projectKeys(folder)) {
    const entry = projects[key];
    const port = validPort((entry as { port?: unknown } | undefined)?.port);
    if (port !== null) {
      return port;
    }
  }
  return null;
}

/** The keys a folder is stored under: its resolved path, and, when a link is in the way, its real path. */
async function projectKeys(folder: string): Promise<string[]> {
  const resolved = path.resolve(folder);
  const keys = [resolved];
  try {
    const real = await fs.realpath(resolved);
    if (real !== resolved) {
      keys.push(real);
    }
  } catch {
    // A folder that cannot be resolved is stored under its resolved path.
  }
  return keys;
}

/** Does a server answer at this address? */
async function answers(server: WorkspaceServer, fetchImpl: typeof fetch = fetch): Promise<boolean> {
  const base = `http://${server.host}:${server.port}`;
  for (const probe of PROBE_PATHS) {
    try {
      const response = await fetchImpl(`${base}${probe}`, {
        signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
      });
      if (response.ok) {
        return true;
      }
    } catch {
      // Nothing listening, or no answer in time: the next probe is not tried.
      return false;
    }
  }
  return false;
}

export interface FindWorkspaceServerOptions {
  /** The workspace folders to look at; the first one with a server wins. */
  folders: readonly string[];
  /** The home directory, for `~/.crystal/projects.json`. */
  home?: string;
  /** The fetch of the probe; tests give their own. */
  fetchImpl?: typeof fetch;
}

/**
 * The server that runs for the workspace, or null: the first folder with a
 * configured port where a server answers. Nothing is ever started.
 */
export async function findWorkspaceServer(
  options: FindWorkspaceServerOptions,
): Promise<WorkspaceServer | null> {
  for (const folder of options.folders) {
    const port = await configuredPort(folder, options.home);
    if (port === null) {
      continue;
    }
    const server: WorkspaceServer = { host: '127.0.0.1', port };
    if (await answers(server, options.fetchImpl)) {
      return server;
    }
  }
  return null;
}
