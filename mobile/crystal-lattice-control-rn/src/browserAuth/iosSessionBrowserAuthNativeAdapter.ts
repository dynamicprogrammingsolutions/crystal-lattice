import {
  NativeEventEmitter,
  NativeModules,
  Platform,
  type EmitterSubscription,
} from 'react-native';
import type {
  PreparedSessionBrowserAuthReceiver,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeEvent,
} from '@crystal-lattice/frontend-sdk';
import { UnavailableSessionBrowserAuthNativeAdapter } from '@crystal-lattice/frontend-sdk';

const EVENT_NAME = 'CrystalLatticeBrowserAuthEvent';

interface BrowserAuthNativeModule {
  prepare(receiver: object): Promise<unknown>;
  present(options: Record<string, unknown>): Promise<void>;
  consumeCallback(flowId: string): Promise<unknown>;
  close(flowId: string): Promise<void>;
  addListener(eventName: string): void;
  removeListeners(count: number): void;
}

interface BrowserAuthEventSource {
  addListener(
    eventName: string,
    listener: (event: unknown) => void
  ): Pick<EmitterSubscription, 'remove'>;
}

interface ProductionBrowserAuthAdapterOptions {
  platform?: string;
  nativeModule?: BrowserAuthNativeModule | null;
  eventSource?: BrowserAuthEventSource;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

export class IOSSessionBrowserAuthNativeAdapter
  implements SessionBrowserAuthNativeAdapter
{
  private readonly nativeModule: BrowserAuthNativeModule;
  private readonly eventSource: BrowserAuthEventSource;

  constructor(
    nativeModule: BrowserAuthNativeModule,
    eventSource?: BrowserAuthEventSource
  ) {
    this.nativeModule = nativeModule;
    this.eventSource =
      eventSource ?? new NativeEventEmitter(nativeModule as never);
  }

  getAvailability() {
    return { available: true };
  }

  async prepare(options: {
    receiver: Parameters<
      SessionBrowserAuthNativeAdapter['prepare']
    >[0]['receiver'];
  }): Promise<PreparedSessionBrowserAuthReceiver> {
    const prepared = await this.nativeModule.prepare(options.receiver);
    if (
      !isRecord(prepared) ||
      typeof prepared.flowId !== 'string' ||
      !prepared.flowId ||
      typeof prepared.redirectUri !== 'string' ||
      !prepared.redirectUri
    ) {
      throw new Error('native_receiver_result_invalid');
    }
    return {
      flowId: prepared.flowId,
      redirectUri: prepared.redirectUri,
    };
  }

  async present(
    options: Parameters<SessionBrowserAuthNativeAdapter['present']>[0]
  ): Promise<void> {
    const ios = options.presentation.ios;
    if (
      ios.kind !== 'as_web_authentication_session' ||
      ios.prefers_ephemeral !== false
    ) {
      throw new Error('native_presentation_contract_invalid');
    }
    await this.nativeModule.present({
      flowId: options.flowId,
      authorizationUrl: options.authorizationUrl,
      presentation: {
        kind: ios.kind,
        prefersEphemeral: false,
      },
    });
  }

  async consumeCallback(
    flowId: string
  ): Promise<{ redirectUrl: string } | null> {
    const callback = await this.nativeModule.consumeCallback(flowId);
    if (callback == null) {
      return null;
    }
    if (
      !isRecord(callback) ||
      typeof callback.redirectUrl !== 'string' ||
      !callback.redirectUrl
    ) {
      throw new Error('native_callback_result_invalid');
    }
    return { redirectUrl: callback.redirectUrl };
  }

  async close(flowId: string): Promise<void> {
    await this.nativeModule.close(flowId);
  }

  subscribe(
    listener: (event: SessionBrowserAuthNativeEvent) => void
  ): () => void {
    const subscription = this.eventSource.addListener(
      EVENT_NAME,
      (rawEvent) => {
        if (
          !isRecord(rawEvent) ||
          typeof rawEvent.flowId !== 'string' ||
          !rawEvent.flowId ||
          !['callback_ready', 'canceled', 'failed'].includes(
            String(rawEvent.type)
          )
        ) {
          return;
        }
        listener({
          type: rawEvent.type as SessionBrowserAuthNativeEvent['type'],
          flowId: rawEvent.flowId,
        });
      }
    );
    return () => subscription.remove();
  }
}

export function createProductionSessionBrowserAuthNativeAdapter(
  options: ProductionBrowserAuthAdapterOptions = {}
): SessionBrowserAuthNativeAdapter {
  const platform = options.platform ?? Platform.OS;
  const nativeModule =
    'nativeModule' in options
      ? options.nativeModule ?? undefined
      : platform === 'ios'
      ? (NativeModules.CrystalLatticeBrowserAuth as
          | BrowserAuthNativeModule
          | undefined)
      : undefined;
  if (platform !== 'ios' || !nativeModule) {
    return new UnavailableSessionBrowserAuthNativeAdapter();
  }
  return new IOSSessionBrowserAuthNativeAdapter(
    nativeModule,
    options.eventSource
  );
}
