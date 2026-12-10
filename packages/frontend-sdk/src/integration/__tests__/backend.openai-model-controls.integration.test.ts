import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import path from 'node:path';

import { expect, it } from 'vitest';

import { RestAgentBackend } from '../../backend/restBackend';
import { FetchTransport } from '../../transport/fetchTransport';
import { getDefaultPinnedConfigRichUiKeys, selectConfigRichUiControls } from '../../uiSchema/richUi';
import { findRepoRoot, startBackendServer, waitForAsync } from '../harness';

it('uses catalog controls and sends only explicit settings through API-key and ChatGPT sessions', async () => {
  const root = findRepoRoot(process.cwd());
  const model = 'gpt-6.2-sol';
  const unknown = 'new-api-model';
  const requests: Array<{ url: string; body: Record<string, any> }> = [];
  const receivedPaths: string[] = [];
  const fixtures = path.join(root, 'plugins/openai_responses/tests/fixtures');
  const { events } = JSON.parse(readFileSync(path.join(fixtures, 'openai_responses_gpt5mini_streaming_events.json'), 'utf8'));
  const stream = events.map((event: any) => `event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`).join('');
  const upstream = createServer(async (req, res) => {
    receivedPaths.push(req.url ?? '');
    if (req.method === 'GET' && req.url === '/v1/models') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        object: 'list',
        data: [model, unknown].map((id) => ({ id, object: 'model', owned_by: 'fixture', created: 1 })),
      }));
      return;
    }
    if (req.method === 'POST' && /\/responses$/.test(req.url ?? '')) {
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      requests.push({ url: req.url!, body: JSON.parse(Buffer.concat(chunks).toString('utf8')) });
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.end(stream);
      return;
    }
    res.writeHead(404).end();
  });
  // The Codex catalog refresh must fall back locally, not depend on GitHub.
  upstream.on('connect', (_req, socket) => socket.destroy());
  upstream.listen(0, '127.0.0.1');
  await once(upstream, 'listening');
  const localUrl = `http://127.0.0.1:${(upstream.address() as AddressInfo).port}`;
  const plugin = 'openai_responses_plugins.openai_responses_';
  let stopBackend: (() => Promise<void>) | undefined;
  try {
    const started = await startBackendServer({
      config: {
        providers: {
          api: { provider: 'openai_responses', model, api_key: 'test-key', base_url: `${localUrl}/v1` },
          chatgpt: {
            provider: 'openai_responses', model, auth_mode: 'chatgpt',
            chatgpt_access_token: 'fixture-token', chatgpt_base_url: `${localUrl}/codex`,
          },
        },
        plugins: [
          `${plugin}provider.OpenAIResponsesProvider`,
          `${plugin}reasoning_extension.OpenAIResponsesReasoningExtension`,
          `${plugin}verbosity_extension.OpenAIResponsesVerbosityExtension`,
          `${plugin}fast_mode_extension.OpenAIResponsesFastModeExtension`,
          'plugins.request_options_feature.RequestOptionsFeature',
        ],
        agents: {
          api: { provider: 'api' },
          chatgpt: { provider: 'chatgpt' },
          configured: {
            provider: 'api', reasoning_effort: 'xhigh', verbosity: 'high',
            fast_mode_tier: 'fast',
          },
        },
      },
      env: {
        PYTHONDONTWRITEBYTECODE: '1',
        PYTHONPATH: ['core/python', 'application/python', 'plugins/openai_responses/src']
          .map((part) => path.join(root, part)).join(path.delimiter),
        HTTPS_PROXY: localUrl, https_proxy: localUrl, NO_PROXY: '127.0.0.1,localhost',
      },
    });
    stopBackend = started.stop;
    const backend = new RestAgentBackend({ transport: new FetchTransport({ baseUrl: started.baseUrl }) });
    for (const agent of ['api', 'chatgpt', 'configured']) {
      const { session } = await backend.createSession({ agentId: agent });
      const id = session.session_id;
      const baseEffort = agent === 'configured' ? 'xhigh' : undefined;
      const baseVerbosity = agent === 'configured' ? 'high' : undefined;
      const baseTier = agent === 'configured' ? 'fast' : undefined;
      const getControls = async () => {
        const elements = await backend.getSessionUiSchema(id);
        return {
          effort: elements.find((element) => element.key === 'reasoning_effort'),
          verbosity: elements.find((element) => element.key === 'verbosity'),
          fastMode: elements.filter((element) => element.plugin === 'openai_responses_fast_mode'),
          composer: selectConfigRichUiControls(elements, 'composer'),
        };
      };
      const send = async () => {
        const cursor = requests.length;
        await backend.sendMessage(id, { message: { role: 'user', content: `Check ${cursor}` } });
        await waitForAsync(async () => {
          const { statuses } = await backend.getSessionRequestStatuses([id]);
          return requests.length === cursor + 1 && statuses[0]?.state === 'succeeded';
        });
        expect(requests).toHaveLength(cursor + 1);
        const captured = requests[cursor];
        expect(captured.url).toBe(agent === 'chatgpt' ? '/codex/responses' : '/v1/responses');
        return captured.body;
      };
      const { effort, verbosity, fastMode, composer } = await getControls();
      if (agent === 'chatgpt') {
        expect(fastMode).toEqual([]);
      } else {
        expect(fastMode.map(({ key }) => key)).toEqual(['fast_mode_tier']);
        expect(fastMode[0]).not.toHaveProperty('default');
        expect(fastMode[0].options).toContainEqual({ value: 'none', label: 'Off' });
        const tierSchema = (await backend.getSessionConfigSchema(id))
          .find(({ key }) => key === 'fast_mode_tier');
        expect(tierSchema).toBeDefined();
        expect(tierSchema).not.toHaveProperty('default');
      }
      const expectedIcons = { reasoning_effort: 'sliders', verbosity: 'align-left' };
      const modelControls = composer.controls.filter(({ element }) =>
        Object.prototype.hasOwnProperty.call(expectedIcons, element.key));
      expect(getDefaultPinnedConfigRichUiKeys(modelControls).sort())
        .toEqual(['reasoning_effort', 'verbosity']);
      for (const { element, richUi } of modelControls) {
        expect(element.icon).toBe(expectedIcons[element.key as keyof typeof expectedIcons]);
        expect(richUi).toMatchObject({ kind: 'dropdown', show_label: false, show_icon: true });
      }
      expect(effort?.options.map(({ value }: { value: string }) => value)).toEqual(['low', 'medium', 'high', 'xhigh', 'max']);
      expect(verbosity?.options.map(({ value }: { value: string }) => value)).toEqual(['low', 'medium', 'high']);
      for (const control of [effort, verbosity]) {
        expect(control?.description).toContain('Codex catalog default: low');
        expect(control).not.toHaveProperty('default');
      }
      const unset = await send();
      expect(unset.text?.verbosity).toBe(baseVerbosity);
      expect(unset.reasoning?.effort).toBe(baseEffort);
      expect(unset.service_tier).toBe(baseTier);

      await backend.patchSessionOverrides(id, {
        reasoning_effort: 'high', verbosity: 'medium', fast_mode_tier: 'fast',
      });
      const explicit = await send();
      expect(explicit.reasoning?.effort).toBe('high');
      expect(explicit.text?.verbosity).toBe('medium');
      expect(explicit.service_tier).toBe(agent === 'chatgpt' ? 'priority' : 'fast');
      await backend.patchSessionOverrides(id, { fast_mode_tier: 'ultrafast' });
      expect((await send()).service_tier).toBe('ultrafast');
      await backend.patchSessionOverrides(id, { fast_mode_tier: 'none' });
      expect((await send()).service_tier).toBeUndefined();
      await backend.deleteSessionOverride(id, 'reasoning_effort');
      await backend.deleteSessionOverride(id, 'verbosity');
      await backend.deleteSessionOverride(id, 'fast_mode_tier');
      expect(await backend.getSessionOverrides(id)).toEqual({});
      const reset = await send();
      expect(reset.text?.verbosity).toBe(baseVerbosity);
      expect(reset.reasoning?.effort).toBe(baseEffort);
      expect(reset.service_tier).toBe(baseTier);

      await backend.patchSessionOverrides(id, { model: unknown });
      const unknownControls = await getControls();
      expect(unknownControls.effort?.options.map(({ value }: { value: string }) => value))
        .toEqual(['none', 'low', 'medium', 'high', 'xhigh', 'max']);
      expect(unknownControls.verbosity?.options).toEqual(verbosity?.options);
      expect(unknownControls.effort?.description).not.toContain('Codex catalog default');
    }
    expect(receivedPaths).toContain('/v1/models');
    expect(receivedPaths.some((url) => url.startsWith('/codex/models'))).toBe(false);
  } finally {
    await stopBackend?.();
    upstream.closeAllConnections();
    await new Promise<void>((resolve) => upstream.close(() => resolve()));
  }
}, 60000);