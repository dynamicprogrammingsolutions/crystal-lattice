// What the application and the window say to each other.
//
// This is the only file that imports from `@tauri-apps`. The types mirror
// the Rust structs in `src-tauri/src`, which serialize in camel case.

import { invoke } from '@tauri-apps/api/core';
import { listen, type UnlistenFn } from '@tauri-apps/api/event';

export type WorkspaceState =
  | 'preparing_plugins'
  | 'starting'
  | 'running'
  | 'not_answering'
  | 'stopped'
  | 'failed'
  | 'needs_attention';

export type WorkspaceAction = 'start' | 'stop' | 'restart' | 'copy_address' | 'logs' | 'remove';

/** One workspace, as the application shows it. */
export interface Workspace {
  name: string;
  folder: string;
  state: WorkspaceState;
  /** The state in words, as `crystal-lattice service status` reports it. */
  text: string;
  address: string | null;
  /** What the user can do, in the order the application offers them. */
  actions: WorkspaceAction[];
  logFile: string | null;
  /** The service's own log level, when it has one. */
  logLevel: string | null;
  /** Where the server writes its application log, when it writes one. */
  applicationLogFile: string | null;
}

/** The two logs of a workspace: what the person would have seen, and what diagnosis needs. */
export type LogSource = 'service' | 'application';

export const LOG_LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR'] as const;

/** What the application knows about the command-line tool it uses. */
export interface CliInfo {
  found: boolean;
  /** The launcher that was found. */
  path: string | null;
  /** The release of the tool, when it says. */
  version: string | null;
  /** How the tool describes its installation. */
  layout: string | null;
  /** Why no tool is in use, when one was found that cannot be used. */
  problem: string | null;
}

/** The outcome of one operation, in the words of the service command. */
export interface ActionOutcome {
  ok: boolean;
  message: string;
}

/** A workspace the user is adding. */
export interface InstallRequest {
  folder: string;
  name: string | null;
  port: number | null;
  network: boolean;
  bonjour: boolean;
}

export const api = {
  listWorkspaces: (): Promise<Workspace[]> => invoke<Workspace[]>('list_workspaces'),
  cliInfo: (): Promise<CliInfo> => invoke<CliInfo>('cli_info'),
  installWorkspace: (request: InstallRequest): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('install_workspace', { request }),
  serviceAction: (name: string, action: WorkspaceAction): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('service_action', { name, action }),
  readLog: (name: string, lines: number, source: LogSource = 'service'): Promise<string> =>
    invoke<string>('read_log', { name, lines, source }),
  revealLogFile: (name: string, source: LogSource = 'service'): Promise<void> =>
    invoke<void>('reveal_log_file', { name, source }),
  /** Sets the log level of a workspace; null is the server's own default. A restart applies it. */
  setLogLevel: (name: string, level: string | null): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('set_log_level', { name, level }),
  copyText: (text: string): Promise<void> => invoke<void>('copy_text', { text }),
  pickFolder: (): Promise<string | null> => invoke<string | null>('pick_folder'),
  confirm: (title: string, message: string, okLabel: string): Promise<boolean> =>
    invoke<boolean>('confirm', { title, message, okLabel }),
  chooseCli: (): Promise<CliInfo> => invoke<CliInfo>('choose_cli'),
  /** The workspaces were listed again. */
  onWorkspacesChanged: (handler: () => void): Promise<UnlistenFn> =>
    listen('workspaces-changed', () => handler()),
  /** The tray's "Add workspace…" was chosen. */
  onShowAdd: (handler: () => void): Promise<UnlistenFn> => listen('show-add', () => handler()),
  /** A workspace's log was asked for from the tray. */
  onShowLog: (handler: (name: string) => void): Promise<UnlistenFn> =>
    listen<string>('show-log', (event) => handler(event.payload)),
  /** Something failed outside the window; the window shows it. */
  onNotice: (handler: (text: string) => void): Promise<UnlistenFn> =>
    listen<string>('notice', (event) => handler(event.payload)),
};
