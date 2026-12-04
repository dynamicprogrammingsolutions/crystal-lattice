import type { SessionBrowserAuthNativeEvent } from '@crystal-lattice/frontend-sdk';

import {
  AndroidSessionBrowserAuthNativeAdapter,
  createProductionSessionBrowserAuthNativeAdapter,
  IOSSessionBrowserAuthNativeAdapter,
} from '../src/browserAuth/sessionBrowserAuthNativeAdapter';

function fixture() {
  let eventListener: ((event: unknown) => void) | null = null;
  const nativeModule = {
    prepare: jest.fn(async () => ({
      flowId: 'flow-1',
      redirectUri: 'http://localhost:1455/auth/callback',
    })),
    present: jest.fn(async () => {}),
    consumeCallback: jest.fn(async () => ({
      redirectUrl:
        'http://localhost:1455/auth/callback?code=secret&state=secret',
    })),
    close: jest.fn(async () => {}),
    addListener: jest.fn(),
    removeListeners: jest.fn(),
  };
  const remove = jest.fn();
  const eventSource = {
    addListener: jest.fn(
      (_name: string, listener: (event: unknown) => void) => {
        eventListener = listener;
        return { remove };
      }
    ),
  };
  return {
    adapter: new IOSSessionBrowserAuthNativeAdapter(nativeModule, eventSource),
    nativeModule,
    eventSource,
    remove,
    emit: (event: unknown) => eventListener?.(event),
  };
}

function androidFixture() {
  const base = fixture();
  return {
    ...base,
    adapter: new AndroidSessionBrowserAuthNativeAdapter(
      base.nativeModule,
      base.eventSource
    ),
  };
}

const receiver = {
  owner: 'ui' as const,
  bind_host: '127.0.0.1' as const,
  advertised_host: 'localhost' as const,
  ports: [1455, 1457],
  path: '/auth/callback',
  bind_before_start: true as const,
  redirect_uri_param: 'redirect_uri',
  one_shot: true as const,
};

const presentation = {
  ios: {
    kind: 'as_web_authentication_session' as const,
    prefers_ephemeral: false,
  },
  android: {
    kind: 'custom_tabs' as const,
  },
};

test('maps prepare, primary presentation, consume, and close to the native module', async () => {
  const { adapter, nativeModule } = fixture();

  await expect(adapter.prepare({ receiver })).resolves.toEqual({
    flowId: 'flow-1',
    redirectUri: 'http://localhost:1455/auth/callback',
  });
  await adapter.present({
    flowId: 'flow-1',
    authorizationUrl: 'https://auth.example/authorize?state=secret',
    presentation,
  });
  await expect(adapter.consumeCallback('flow-1')).resolves.toEqual({
    redirectUrl: 'http://localhost:1455/auth/callback?code=secret&state=secret',
  });
  await adapter.close('flow-1');

  expect(nativeModule.prepare).toHaveBeenCalledWith(receiver);
  expect(nativeModule.present).toHaveBeenCalledWith({
    flowId: 'flow-1',
    authorizationUrl: 'https://auth.example/authorize?state=secret',
    presentation: {
      kind: 'as_web_authentication_session',
      prefersEphemeral: false,
    },
  });
  expect(nativeModule.close).toHaveBeenCalledWith('flow-1');
});

test('emits only validated safe event identity', () => {
  const { adapter, eventSource, emit, remove } = fixture();
  const events: SessionBrowserAuthNativeEvent[] = [];
  const unsubscribe = adapter.subscribe((event) => events.push(event));

  emit({
    type: 'callback_ready',
    flowId: 'flow-1',
    redirectUrl: 'must-not-forward',
    code: 'must-not-forward',
  });
  emit({ type: 'unknown', flowId: 'flow-1' });
  emit({ type: 'failed' });

  expect(eventSource.addListener).toHaveBeenCalledWith(
    'CrystalLatticeBrowserAuthEvent',
    expect.any(Function)
  );
  expect(events).toEqual([
    {
      type: 'callback_ready',
      flowId: 'flow-1',
    },
  ]);
  unsubscribe();
  expect(remove).toHaveBeenCalledTimes(1);
});

test('rejects ephemeral or non-primary presentation requests', async () => {
  const { adapter, nativeModule } = fixture();

  await expect(
    adapter.present({
      flowId: 'flow-1',
      authorizationUrl: 'https://auth.example/authorize',
      presentation: {
        ...presentation,
        ios: {
          ...presentation.ios,
          prefers_ephemeral: true,
        },
      },
    })
  ).rejects.toThrow('native_presentation_contract_invalid');
  expect(nativeModule.present).not.toHaveBeenCalled();
});

test('maps Android Custom Tabs presentation to the native module', async () => {
  const { adapter, nativeModule } = androidFixture();

  await adapter.present({
    flowId: 'flow-1',
    authorizationUrl: 'https://auth.example/authorize?state=secret',
    presentation,
  });

  expect(nativeModule.present).toHaveBeenCalledWith({
    flowId: 'flow-1',
    authorizationUrl: 'https://auth.example/authorize?state=secret',
    presentation: {
      kind: 'custom_tabs',
    },
  });
});

test('rejects a non-Custom-Tabs Android request before native presentation', async () => {
  const { adapter, nativeModule } = androidFixture();
  await expect(adapter.present({
    flowId: 'flow-1',
    authorizationUrl: 'https://auth.example/authorize',
    presentation: {
      ...presentation,
      android: { kind: 'webview' as never },
    },
  })).rejects.toThrow('native_presentation_contract_invalid');
  expect(nativeModule.present).not.toHaveBeenCalled();
});

test('rejects malformed native receiver and callback results', async () => {
  const { adapter, nativeModule } = androidFixture();
  nativeModule.prepare.mockResolvedValueOnce({ flowId: '', redirectUri: '' });
  await expect(adapter.prepare({ receiver })).rejects.toThrow(
    'native_receiver_result_invalid'
  );
  nativeModule.consumeCallback.mockResolvedValueOnce({ redirectUrl: '' });
  await expect(adapter.consumeCallback('flow-1')).rejects.toThrow(
    'native_callback_result_invalid'
  );
});

test('makes a linked iOS native module available in production', () => {
  const { nativeModule, eventSource } = fixture();

  const adapter = createProductionSessionBrowserAuthNativeAdapter({
    platform: 'ios',
    nativeModule,
    eventSource,
  });

  expect(adapter.getAvailability()).toEqual({ available: true });
});

test('makes linked platform modules available and missing modules unavailable', () => {
  const { nativeModule, eventSource } = fixture();

  const android = createProductionSessionBrowserAuthNativeAdapter({
    platform: 'android',
    nativeModule,
    eventSource,
  });
  const missingIOSModule = createProductionSessionBrowserAuthNativeAdapter({
    platform: 'ios',
    nativeModule: null,
    eventSource,
  });
  const missingAndroidModule = createProductionSessionBrowserAuthNativeAdapter({
    platform: 'android',
    nativeModule: null,
  });

  expect(android.getAvailability()).toEqual({ available: true });
  expect(missingIOSModule.getAvailability()).toMatchObject({
    available: false,
  });
  expect(missingAndroidModule.getAvailability()).toMatchObject({
    available: false,
  });
});
