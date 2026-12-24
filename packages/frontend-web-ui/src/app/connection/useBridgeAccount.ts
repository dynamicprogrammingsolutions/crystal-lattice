import { useSyncExternalStore } from 'react';

import type { BridgeAccount, BridgeAccountState } from './bridgeAccount';

const noAccount: BridgeAccountState = {
  status: 'unknown',
  servers: [],
  busy: false,
  error: null,
};
const subscribeToNothing = () => () => {};

/** The account's state, as React sees it: rerendered on every change. */
export function useBridgeAccountState(account: BridgeAccount | null): BridgeAccountState {
  return useSyncExternalStore(
    account ? account.subscribe : subscribeToNothing,
    account ? account.getState : () => noAccount,
    account ? account.getState : () => noAccount,
  );
}
