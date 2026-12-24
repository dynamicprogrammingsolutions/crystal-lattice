/**
 * The account a bridge signs in with, and the checks on a token.
 *
 * Pure functions, shared by every frontend: the profile of a bridge, the id
 * that keys its saved credential, the claims of an access token, and whether
 * a token fits a profile.
 */

/** The provider and the public client a bridge signs in with. */
export interface BridgeLoginProfile {
  issuer: string;
  clientId: string;
  scopes: readonly string[];
  audience?: string;
}

/** The claims of an access token this code reads. */
export interface BridgeTokenClaims {
  iss?: string;
  sub?: string;
  name?: string;
  preferred_username?: string;
  aud?: string | string[];
  scope?: string;
  [claim: string]: unknown;
}

/** The key of a profile's saved credential: the issuer and the client. */
export function loginProfileId(profile: BridgeLoginProfile): string {
  return `${profile.issuer}|${profile.clientId}`;
}

/** The claims of a token's payload, or null when it is not such a token. */
export function bridgeTokenClaims(token: string): BridgeTokenClaims | null {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const alphabet =
      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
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
    const parsed: unknown = JSON.parse(decodeURIComponent(encoded));
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return null;
    }
    return parsed as BridgeTokenClaims;
  } catch {
    return null;
  }
}

/**
 * Whether a token was issued for a profile: by its issuer, for its audience,
 * and with its scopes. A token whose payload cannot be read counts only when
 * the profile asks for no audience.
 */
export function tokenMatchesBridgeProfile(
  token: string,
  profile: BridgeLoginProfile,
  grantedScope?: string,
): boolean {
  try {
    const claims = bridgeTokenClaims(token);
    if (!claims) return token.split(".").length !== 3 && !profile.audience;
    if (claims.iss !== profile.issuer) return false;
    const audiences = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
    if (!profile.audience) return true;
    const scope = grantedScope ?? claims.scope;
    const scopes = new Set(typeof scope === "string" ? scope.split(/\s+/) : []);
    return (
      audiences.includes(profile.audience) &&
      profile.scopes.every((item) => scopes.has(item))
    );
  } catch {
    return false;
  }
}

/** Whether a host is this machine itself. */
export function isLoopbackHost(hostname: string): boolean {
  return (
    hostname === "localhost" ||
    hostname.endsWith(".localhost") ||
    hostname === "127.0.0.1" ||
    hostname === "[::1]"
  );
}
