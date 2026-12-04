import { Linking, NativeModules, Platform } from "react-native";
import { bridgeBrowser } from "../bridgeBrowser";

test("iOS receives bridge login through the system authentication session", async () => {
  const originalPlatform = Platform.OS;
  const originalModule = NativeModules.CrystalLatticeBrowserAuth;
  const redirect = "crystal-lattice://bridge-auth/callback";
  const callback = redirect + "?code=authorization-code&state=attempt";
  const openBridgeBrowser = jest.fn().mockResolvedValue(callback);
  const addListener = jest.spyOn(Linking, "addEventListener");
  try {
    Platform.OS = "ios";
    NativeModules.CrystalLatticeBrowserAuth = { openBridgeBrowser };
    const buildUrl = (uri: string) =>
      `https://issuer.example/authorize?redirect_uri=${encodeURIComponent(uri)}`;

    await expect(bridgeBrowser(buildUrl)).resolves.toEqual({
      redirect,
      callback,
    });
    expect(openBridgeBrowser).toHaveBeenCalledWith(buildUrl(redirect));
    expect(addListener).not.toHaveBeenCalled();
  } finally {
    Platform.OS = originalPlatform;
    NativeModules.CrystalLatticeBrowserAuth = originalModule;
    addListener.mockRestore();
  }
});