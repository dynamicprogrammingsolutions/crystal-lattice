import { useCallback, useEffect, useState } from "react";
import type { MobileBridgeAuthManager } from "./mobileBridgeAuth";

export const bridgeLoginAction = {
  key: "bridgeLogin",
  label: "Log in",
  iconName: "user",
} as const;

export interface BridgeLoginActionState {
  available: boolean;
  busy: boolean;
  run: () => Promise<void>;
}

export function useBridgeLoginAction({
  manager,
  url,
  profileHint,
  onLogin,
}: {
  manager?: MobileBridgeAuthManager;
  url?: string;
  profileHint?: string;
  onLogin?: (url: string) => Promise<void>;
}): BridgeLoginActionState {
  const configured = Boolean(manager && url && onLogin);
  const hint = Boolean(profileHint?.includes("|"));
  const [observed, setObserved] = useState({ url, available: hint });
  const [busy, setBusy] = useState(false);
  const available =
    configured && (observed.url === url ? observed.available : hint);
  useEffect(() => {
    if (!configured || !manager || !url) return;
    let active = true;
    setObserved({ url, available: hint });
    const timer = setTimeout(() => {
      void manager
        .bridgeProfile(url)
        .then((profile) => {
          if (active) setObserved({ url, available: profile !== null });
        })
        .catch(() => {});
    }, 300);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [configured, manager, url, hint]);

  const run = useCallback(async () => {
    if (!available || busy || !onLogin || !url) return;
    setBusy(true);
    try {
      await onLogin(url);
    } finally {
      setBusy(false);
    }
  }, [available, busy, onLogin, url]);
  return { available, busy, run };
}
