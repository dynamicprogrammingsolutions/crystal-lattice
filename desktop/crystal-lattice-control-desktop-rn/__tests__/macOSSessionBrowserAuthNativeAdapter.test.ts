import type { SessionBrowserAuthNativeEvent } from '@crystal-lattice/frontend-sdk';

import {
  MacOSSessionBrowserAuthNativeAdapter,
  createProductionSessionBrowserAuthNativeAdapter,
  type DesktopBrowserAuthNativeModule,
} from '../src/browserAuth/macOSSessionBrowserAuthNativeAdapter';

function fixture() {
  let eventListener: ((event: unknown) => void) | null = null;
  const nativeModule: DesktopBrowserAuthNativeModule = {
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
  const eventSource = {
    addListener: jest.fn(
      (_eventName: string, listener: (event: unknown) => void) => {
        eventListener = listener;
        return {
          remove: jest.fn(() => {
            eventListener = null;
          }),
        };
      },
    ),
  };
  return {
    nativeModule,
    eventSource,
    emit: (event: unknown) => eventListener?.(event),
    adapter: new MacOSSessionBrowserAuthNativeAdapter(
      nativeModule,
      eventSource,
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
  macos: {
    kind: 'default_system_browser' as const,
  },
};

test('maps prepare, default-browser presentation, callback consumption, and close', async () => {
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
    presentation: { kind: 'default_system_browser' },
  });
  expect(nativeModule.close).toHaveBeenCalledWith('flow-1');
});

test('forwards only bounded flow events and rejects non-default presentation', async () => {
  const { adapter, eventSource, emit } = fixture();
  const events: SessionBrowserAuthNativeEvent[] = [];
  const unsubscribe = adapter.subscribe(event => events.push(event));

  emit({ type: 'callback_ready', flowId: 'flow-1', redirectUrl: 'secret' });
  emit({ type: 'other', flowId: 'flow-1' });
  emit({ type: 'failed', flowId: '' });
  expect(events).toEqual([{ type: 'callback_ready', flowId: 'flow-1' }]);
  expect(eventSource.addListener).toHaveBeenCalledWith(
    'CrystalLatticeDesktopBrowserAuthEvent',
    expect.any(Function),
  );

  await expect(
    adapter.present({
      flowId: 'flow-1',
      authorizationUrl: 'https://auth.example/authorize',
      presentation: {
        ...presentation,
        macos: undefined,
      },
    }),
  ).rejects.toThrow('native_presentation_contract_invalid');
  unsubscribe();
});

test('production factory remains unavailable outside macOS or without its module', () => {
  const { nativeModule, eventSource } = fixture();
  expect(
    createProductionSessionBrowserAuthNativeAdapter({
      platform: 'macos',
      nativeModule,
      eventSource,
    }).getAvailability(),
  ).toEqual({ available: true });
  expect(
    createProductionSessionBrowserAuthNativeAdapter({
      platform: 'ios',
      nativeModule,
      eventSource,
    }).getAvailability().available,
  ).toBe(false);
  expect(
    createProductionSessionBrowserAuthNativeAdapter({
      platform: 'macos',
      nativeModule: null,
    }).getAvailability().available,
  ).toBe(false);
});
