import type { BridgeServer, WebSocketFactory } from "./bridgeTransport";
import { loginProfileId } from "../bridgeAuth/bridgeLoginProfile";
import { BridgeTransport } from "./bridgeTransport";
import type {
  PathPrefixTimeoutRule,
  Transport,
  TransportTimeoutRule,
} from "./transport";
import { HttpBridgeTransport } from "./httpBridgeTransport";
import { HybridBridgeTransport } from "./hybridBridgeTransport";
import { deriveBridgeWebSocketUrl } from "./bridgeAddress";

export type BridgeTransportMode = "websocket" | "http" | "hybrid";

export type BridgeAuthenticationMode =
  "local_open" | "static_server_token" | "oidc";
export type BridgePairingMode = "required" | "disabled";

export interface BridgeAuthenticationDescriptor {
  version: 1;
  authentication:
    | { mode: "local_open" }
    | { mode: "static_server_token" }
    | {
        mode: "oidc";
        provider: "oidc";
        issuer: string;
        client_id: string;
        audience: string;
        scopes: string[];
        flows: {
          authorization_code_pkce: boolean;
          device_authorization: boolean;
        };
      };
  pairing: {
    mode: BridgePairingMode;
  };
}

export type BridgeAccessTokenProvider = () =>
  string | null | Promise<string | null>;

export function bridgeAuthenticationProfileId(
  descriptor: BridgeAuthenticationDescriptor,
): string {
  const authentication = descriptor.authentication;
  // The key is the same one the saved sign-in is kept under.
  return authentication.mode === "oidc"
    ? loginProfileId({
        issuer: authentication.issuer,
        clientId: authentication.client_id,
        scopes: authentication.scopes,
      })
    : authentication.mode;
}

export interface BridgeConnectionTransport extends Transport {
  connect(): Promise<void>;
  disconnect(): void;
  prepareForResume(): void;
  getAuthenticationDescriptor(): BridgeAuthenticationDescriptor | null;
  getPairingToken(): string | null;
  getServerId(): string | null;
  isPaired(): boolean;
  listServers(): Promise<BridgeServer[]>;
  authorizeServer(serverId: string): Promise<void>;
  requestPairing(serverId: string): Promise<void>;
  submitPairingCode(serverId: string, code: string): Promise<void>;
}

export interface BridgeConnectionTransportOptions {
  bridgeUrl: string;
  bridgeHttpBaseUrl?: string;
  mode?: BridgeTransportMode;
  serverId?: string | null;
  pairingToken?: string | null;
  accessTokenProvider?: BridgeAccessTokenProvider;
  clientId?: string;
  fetchImpl?: typeof fetch;
  wsFactory?: WebSocketFactory;
  defaultRequestTimeoutMs?: number;
  connectTimeoutMs?: number;
  heartbeatIntervalMs?: number;
  heartbeatTimeoutMs?: number;
  debug?: boolean;
  logger?: (msg: string, meta?: any) => void;
  timeoutRules?: TransportTimeoutRule[];
  timeoutMsByPathPrefix?: PathPrefixTimeoutRule[];
}

export function createBridgeConnectionTransport(
  options: BridgeConnectionTransportOptions,
): BridgeConnectionTransport {
  const mode = options.mode ?? "http";
  if (mode === "http") {
    return new HttpBridgeTransport(options);
  }
  if (mode === "hybrid") {
    return new HybridBridgeTransport({
      ...options,
      bridgeUrl: deriveBridgeWebSocketUrl(options.bridgeUrl),
    });
  }
  return new BridgeTransport({
    bridgeUrl: deriveBridgeWebSocketUrl(options.bridgeUrl),
    serverId: options.serverId,
    pairingToken: options.pairingToken,
    accessTokenProvider: options.accessTokenProvider,
    clientId: options.clientId,
    wsFactory: options.wsFactory,
    defaultRequestTimeoutMs: options.defaultRequestTimeoutMs,
    connectTimeoutMs: options.connectTimeoutMs,
    heartbeatIntervalMs: options.heartbeatIntervalMs,
    heartbeatTimeoutMs: options.heartbeatTimeoutMs,
    debug: options.debug,
    logger: options.logger,
    timeoutRules: options.timeoutRules,
    timeoutMsByPathPrefix: options.timeoutMsByPathPrefix,
  });
}
