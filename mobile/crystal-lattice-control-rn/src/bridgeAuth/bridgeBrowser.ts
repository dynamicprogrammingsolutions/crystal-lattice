import { Linking, NativeModules, Platform } from "react-native";

const redirect = "crystal-lattice://bridge-auth/callback";
const timeoutMs = 5 * 60_000;

export async function bridgeBrowser(buildUrl: (redirect: string) => string) {
  const authorizationUrl = buildUrl(redirect);
  if (Platform.OS === "ios") {
    const native = NativeModules.CrystalLatticeBrowserAuth;
    if (!native?.openBridgeBrowser) {
      throw new Error("bridge_auth_browser_unavailable");
    }
    const callback: string = await native.openBridgeBrowser(authorizationUrl);
    return { redirect, callback };
  }
  if (Platform.OS !== "android") {
    throw new Error("bridge_auth_browser_unavailable");
  }

  let subscription: ReturnType<typeof Linking.addEventListener> | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    const callback = await new Promise<string>((resolve, reject) => {
      timer = setTimeout(
        () => reject(new Error("bridge_auth_browser_expired")),
        timeoutMs
      );
      subscription = Linking.addEventListener("url", ({ url }) => {
        if (url.startsWith(redirect + "?")) resolve(url);
      });
      void Linking.openURL(authorizationUrl).catch(() => {
        reject(new Error("bridge_auth_browser_failed"));
      });
    });
    return { redirect, callback };
  } finally {
    clearTimeout(timer);
    subscription?.remove();
  }
}

export function createBridgePkce(): Promise<{
  verifier: string;
  challenge: string;
  state: string;
}> {
  const source =
    Platform.OS === "ios"
      ? NativeModules.CrystalLatticeBrowserAuth
      : NativeModules.BridgePkce;
  if (!source?.createPkce) throw new Error("bridge_auth_pkce_unavailable");
  return source.createPkce();
}
