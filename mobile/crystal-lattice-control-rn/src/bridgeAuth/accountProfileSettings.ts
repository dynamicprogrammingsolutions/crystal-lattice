import type { KeyValueStore } from "@crystal-lattice/frontend-sdk";

export interface BridgeLoginProfile {
  issuer: string;
  clientId: string;
  scopes: readonly string[];
  audience?: string;
}

export const DEFAULT_LOGIN_PROFILE: BridgeLoginProfile = {
  issuer: "https://authdemo.crystallattice.dev/application/o/crystal-bridge/",
  clientId: "crystal-bridge-public",
  scopes: ["openid", "profile", "email", "offline_access"],
};

const STORAGE_KEY = "clc_bridge_account_settings_v1";

export function loginProfileId(profile: BridgeLoginProfile): string {
  return `${profile.issuer}|${profile.clientId}`;
}

export function bridgeTokenClaims(token: string): {iss?: string; sub?: string; name?: string; preferred_username?: string; aud?: string | string[]; scope?: string} | null {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    let bits = 0;
    let buffer = 0;
    let encoded = "";
    for (const character of parts[1]) {
      const value = alphabet.indexOf(character);
      if (value < 0) return null;
      buffer = (buffer << 6) | value;
      bits += 6;
      if (bits >= 8) {
        bits -= 8;
        encoded += "%" + ((buffer >> bits) & 255).toString(16).padStart(2, "0");
        buffer &= (1 << bits) - 1;
      }
    }
    return JSON.parse(decodeURIComponent(encoded));
  } catch { return null; }
}

export function tokenMatchesBridgeProfile(
  token: string, profile: BridgeLoginProfile, grantedScope?: string,
): boolean {
  try {
    const claims = bridgeTokenClaims(token);
    if (!claims) return token.split(".").length !== 3 && !profile.audience;
    if (claims.iss !== profile.issuer) return false;
    const audiences = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
    if (!profile.audience) return true;
    const scope = grantedScope ?? claims.scope;
    const scopes = new Set(typeof scope === "string" ? scope.split(/\s+/) : []);
    return audiences.includes(profile.audience) && profile.scopes.every(item => scopes.has(item));
  } catch {
    return false;
  }
}

export function validateLoginProfile(issuer: string, clientId: string): BridgeLoginProfile {
  const url = new URL(issuer.trim());
  if (
    url.protocol !== "https:" || !url.hostname || url.username || url.password ||
    url.search || url.hash || !clientId.trim()
  ) {
    throw new Error("Enter an HTTPS login-server URL and a public client ID.");
  }
  return { issuer: url.href, clientId: clientId.trim(), scopes: DEFAULT_LOGIN_PROFILE.scopes };
}

export async function loadAccountSettings(store: KeyValueStore): Promise<BridgeLoginProfile> {
  const raw = await store.get(STORAGE_KEY);
  if (!raw) return DEFAULT_LOGIN_PROFILE;
  const data = JSON.parse(raw);
  if (data.version !== 1 || typeof data.issuer !== "string" || typeof data.clientId !== "string") {
    throw new Error("Saved account settings could not be read.");
  }
  return validateLoginProfile(data.issuer, data.clientId);
}

export async function saveAccountSettings(
  store: KeyValueStore, profile: BridgeLoginProfile,
): Promise<void> {
  const checked = validateLoginProfile(profile.issuer, profile.clientId);
  await store.set(STORAGE_KEY, JSON.stringify({
    version: 1, issuer: checked.issuer, clientId: checked.clientId,
  }));
}