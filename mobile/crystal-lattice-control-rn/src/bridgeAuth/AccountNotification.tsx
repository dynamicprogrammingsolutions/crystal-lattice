import React from "react";
import { normalizeDisplayEnvelope } from "@crystal-lattice/frontend-sdk";
import { NotificationBannerHost } from "@crystal-lattice/frontend-rn-components";

export interface LocalAccountNotice {
  key: string;
  required?: boolean;
  mismatch?: boolean;
  denied?: boolean;
  retry: () => Promise<void>;
}

export function AccountNotification({
  notice, onDismiss,
}: { notice: LocalAccountNotice | null; onDismiss: () => void }) {
  if (!notice) return null;
  const envelope = normalizeDisplayEnvelope({
    id: notice.key, source: "application_notification", ownershipScope: "connection",
    display: {
      format: "text", title: notice.mismatch ? "Switch bridge account" : notice.required ? "Bridge login required" : "Sign-in needs attention",
      body: notice.mismatch ? "This connection belongs to another account. Switch accounts to reconnect." :
        notice.denied ? "Sign-in was canceled or access was denied. Try again with an account that has bridge access." :
        notice.required ? "Log in to this bridge to discover your servers and reconnect." :
        "Sign-in could not be completed. Try again to continue.",
      presentation: "banner", variant: "warning", dismissible: true,
      actions: [{
        kind: "invoke_ui_element", id: "login", label: notice.mismatch ? "Switch account" : "Log in",
        plugin: "mobile_bridge_account", element_id: "login", ui_type: "mobile_account_login",
      }],
    },
  });
  return (
    <NotificationBannerHost
      testID="account-notification" items={[{ envelope }]} layout="flow"
      onDismiss={onDismiss}
      onFollowupAction={action => {
        if (action.kind === "invoke_ui_element" && action.plugin === "mobile_bridge_account") {
          void notice.retry();
        }
      }}
    />
  );
}