/**
 * The account of a bridge, and its errors in words.
 *
 * The module lives in the shared SDK, beside the sign-in core, since a host
 * process drives the same account that a page does. Its names are kept here
 * for the UI package, which read them from this file first.
 */
export { createBridgeAccount, describeAccountError } from '@crystal-lattice/frontend-sdk';
export type {
  AccountStatus,
  BridgeAccount,
  BridgeAuthorization,
  BridgeControlOptions,
  BridgeControlPort,
  BridgeLoginPort,
} from '@crystal-lattice/frontend-sdk';
import type { BridgeAccountSnapshot } from '@crystal-lattice/frontend-sdk';

/** The account's state as the UI reads it. (The SDK's `BridgeAccountState` is the core's status word.) */
export type BridgeAccountState = BridgeAccountSnapshot;
