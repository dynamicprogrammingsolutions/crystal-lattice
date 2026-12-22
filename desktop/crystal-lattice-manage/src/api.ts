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

export type WorkspaceAction =
  'connect' | 'start' | 'stop' | 'restart' | 'copy_address' | 'logs' | 'reinstall' | 'remove';

/**
 * How a client can reach a workspace's server, as `crystal-lattice service
 * status` reports it.
 */
export interface Reach {
  /** `http://127.0.0.1:<port>`: for Crystal Lattice Control Desktop on this computer. */
  localUrl: string | null;
  /** The address for a phone on this network, only when `network` is true. */
  networkUrl: string | null;
  /** Whether other devices on this network can reach the server. */
  network: boolean;
  /** Whether the server advertises itself on this network (Bonjour), which is experimental. */
  bonjour: boolean;
  bonjourName: string | null;
  /** Whether the running server is in fact registered, when it says. */
  bonjourRegistered: boolean | null;
  /** Whether the server registers with a bridge, which works from anywhere. */
  bridgeEnabled: boolean;
  bridgeUrl: string | null;
  bridgeName: string | null;
  /** `connected`, `connecting`, `sign_in_required`, `error`, `disconnected`, or `not_configured`. */
  bridgeState: string | null;
}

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
  /** The ways to reach the server beyond `address`, which is the one on this computer. */
  reach: Reach;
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

/** Where the command-line tool is installed from. */
export type CliInstallSource = 'bundled' | 'download';

/** What the application offers for setting up the command-line tool. */
export interface SetupOffer {
  /** The application ships an archive, so installing downloads nothing. */
  bundled: boolean;
}

/** What is happening while the command-line tool is installed. */
export type CliInstallProgress =
  | { step: 'downloading'; version: string; received: number; total: number | null }
  | { step: 'unpacking' | 'verifying' | 'linking'; version: string };

/** The application's own settings. */
export interface AppSettings {
  startAtSignIn: boolean;
  /** What a new installation offers before the user has said. */
  startAtSignInDefault: boolean;
  firstRunDone: boolean;
  cliPath: string | null;
  /** Whether the Dock shows an icon (macOS). */
  dockIcon: boolean;
  /** Only where the setting decides: on macOS, in a build that leaves it to the user. */
  dockIconFollowsSetting: boolean;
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
  /** Whether the server registers with the bridge named in the user's configuration. */
  bridge: boolean;
  /** A name advertised on this network, when the user chose one. */
  bonjourServiceName: string | null;
  /** A name at the bridge, when the user chose one. */
  bridgeDisplayName: string | null;
}

/** What installing a workspace's service again may change; null leaves a thing as it is. */
export interface ReinstallRequest {
  network: boolean | null;
  bonjour: boolean | null;
  bridge: boolean | null;
  /** An empty string clears the name, so the workspace's own is used. */
  bonjourServiceName: string | null;
  bridgeDisplayName: string | null;
  port: number | null;
}

/** The bridge of this computer: its address is in the user's configuration. */
export interface BridgeOverview {
  configured: boolean;
  url: string | null;
  /** The host a person reads. */
  host: string | null;
  /** `authenticated`, `logged_out`, `expired`, `pending`, or `temporarily_unavailable`. */
  signIn: string | null;
  /** Why the sign-in state could not be read, when it could not. */
  problem: string | null;
}

/** What a bridge says when its address is checked. */
export interface BridgeCheck {
  url: string;
  reachable: boolean;
  error: string | null;
  /** How the bridge signs people in, in a few words. */
  signIn: string | null;
}

/** What happens while signing in to the bridge. */
export interface SignInEvent {
  state: 'pending' | 'authenticated' | 'failed' | 'canceled' | string;
  /** Where to finish the sign-in, while it is pending. */
  url: string | null;
  /** The code to enter, when the bridge's provider needs one. */
  code: string | null;
  requiresUserCode: boolean | null;
  error: string | null;
  /** The workspace the sign-in is for, when it is for one only. */
  workspace: string | null;
  /** Whether nothing more will happen. */
  done: boolean;
}

export const api = {
  listWorkspaces: (): Promise<Workspace[]> => invoke<Workspace[]>('list_workspaces'),
  cliInfo: (): Promise<CliInfo> => invoke<CliInfo>('cli_info'),
  installWorkspace: (request: InstallRequest): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('install_workspace', { request }),
  /** Installs a workspace's service again from its own definition, changing what is named. The server restarts. */
  reinstallWorkspace: (name: string, request: ReinstallRequest): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('reinstall_workspace', { name, request }),
  /** Opens a web address in the default browser. */
  openExternal: (url: string): Promise<void> => invoke<void>('open_external', { url }),
  /** The bridge of this computer: whether an address is set, and the sign-in. */
  bridgeOverview: (): Promise<BridgeOverview> => invoke<BridgeOverview>('bridge_overview'),
  /** The demonstration bridge's address, as the tool would use it. */
  bridgeDefaultAddress: (): Promise<string> => invoke<string>('bridge_default_address'),
  /** Asks a bridge whether it answers and how it signs people in. Nothing is set. */
  bridgeCheck: (address: string | null): Promise<BridgeCheck> =>
    invoke<BridgeCheck>('bridge_check', { address }),
  /** Sets the bridge address of this computer in the user's configuration. */
  bridgeSetAddress: (address: string): Promise<BridgeOverview> =>
    invoke<BridgeOverview>('bridge_set_address', { address }),
  /** Removes the bridge address of this computer. */
  bridgeClearAddress: (): Promise<BridgeOverview> => invoke<BridgeOverview>('bridge_clear_address'),
  /** Starts the bridge sign-in; what happens is told by `onBridgeSignIn`. Without a folder it is for the computer. */
  bridgeSignIn: (folder: string | null): Promise<void> =>
    invoke<void>('bridge_sign_in', { folder }),
  bridgeCancelSignIn: (): Promise<void> => invoke<void>('bridge_cancel_sign_in'),
  /** Restarts the workspaces that use the bridge. */
  restartBridgeWorkspaces: (): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('restart_bridge_workspaces'),
  /** What happens while signing in to the bridge. */
  onBridgeSignIn: (handler: (event: SignInEvent) => void): Promise<UnlistenFn> =>
    listen<SignInEvent>('bridge-sign-in', (event) => handler(event.payload)),
  /** A workspace's ways to connect were asked for from the tray. */
  onShowConnect: (handler: (name: string) => void): Promise<UnlistenFn> =>
    listen<string>('show-connect', (event) => handler(event.payload)),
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
  setupOffer: (): Promise<SetupOffer> => invoke<SetupOffer>('setup_offer'),
  /** Installs the command-line tool into its stable location; what happens is told by `onCliInstallProgress`. */
  installCli: (source: CliInstallSource): Promise<ActionOutcome> =>
    invoke<ActionOutcome>('install_cli', { source }),
  settings: (): Promise<AppSettings> => invoke<AppSettings>('app_settings'),
  /** Switches starting at sign-in on or off; returns whether the system now does. */
  setStartAtSignIn: (enabled: boolean): Promise<boolean> =>
    invoke<boolean>('set_start_at_sign_in', { enabled }),
  setDockIcon: (enabled: boolean): Promise<boolean> =>
    invoke<boolean>('set_dock_icon', { enabled }),
  /** Marks the first run as completed or skipped. */
  completeFirstRun: (): Promise<void> => invoke<void>('complete_first_run'),
  /** Opens the mobile application's instructions in the default browser. */
  openMobileInstructions: (): Promise<void> => invoke<void>('open_mobile_instructions'),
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
  /** What is happening while the command-line tool is installed. */
  onCliInstallProgress: (handler: (progress: CliInstallProgress) => void): Promise<UnlistenFn> =>
    listen<CliInstallProgress>('cli-install-progress', (event) => handler(event.payload)),
  /** The tray's "Settings…" was chosen. */
  onShowSettings: (handler: () => void): Promise<UnlistenFn> =>
    listen('show-settings', () => handler()),
  /** The tray's "Set up…" was chosen. */
  onShowSetup: (handler: () => void): Promise<UnlistenFn> => listen('show-setup', () => handler()),
};
