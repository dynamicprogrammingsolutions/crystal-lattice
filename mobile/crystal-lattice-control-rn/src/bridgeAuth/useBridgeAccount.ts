import { useCallback, useEffect, useState } from "react";
import { AppState } from "react-native";
import type { KeyValueStore } from "@crystal-lattice/frontend-sdk";
import { usePersistedValue } from "../settings/usePersistedValue";
import {
  DEFAULT_LOGIN_PROFILE, loadAccountSettings, saveAccountSettings,
  loginProfileId, type BridgeLoginProfile,
} from "./accountProfileSettings";
import type { MobileBridgeAuthManager } from "./mobileBridgeAuth";

type AccountStatus = Awaited<ReturnType<MobileBridgeAuthManager["accountStatus"]>>;

export function useBridgeAccount(manager: MobileBridgeAuthManager, store: KeyValueStore) {
  const settings = usePersistedValue(
    store, DEFAULT_LOGIN_PROFILE, loadAccountSettings, saveAccountSettings,
  );
  const [observed, setObserved] = useState<{ key: string; status: AccountStatus; resolved: boolean }>({
    key: loginProfileId(settings.value), status: { state: "signed_out" }, resolved: false,
  });
  const status: AccountStatus = observed.key === loginProfileId(settings.value)
    ? observed.status : { state: "signed_out" };
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    let revision = 0;
    const refresh = () => {
      if (!settings.hydrated) return;
      const current = ++revision;
      void manager.accountStatus(settings.value).then(value => {
        if (active && current === revision) setObserved({
          key: loginProfileId(settings.value), status: value, resolved: true,
        });
      });
    };
    refresh();
    const unsubscribe = manager.subscribe(refresh);
    const appState = AppState.addEventListener("change", value => {
      if (value === "active") refresh();
    });
    return () => { active = false; unsubscribe(); appState.remove(); };
  }, [manager, settings.hydrated, settings.value]);

  const login = useCallback(async () => {
    setBusy(true);
    try {
      if (status.state === "signed_in") await manager.loginProfile(settings.value, true);
      else await manager.loginProfile(settings.value);
    }
    finally { setBusy(false); }
  }, [manager, settings.value, status.state]);
  const logout = useCallback(
    () => manager.logoutProfile(settings.value), [manager, settings.value],
  );
  const update = useCallback(
    (profile: BridgeLoginProfile) => settings.update(() => profile), [settings.update],
  );
  return {
    profile: settings.value, loaded: settings.hydrated, error: settings.error,
    statusReady: observed.resolved && observed.key === loginProfileId(settings.value),
    status, busy, login, logout, update,
  };
}

export type MobileBridgeAccount = ReturnType<typeof useBridgeAccount>;