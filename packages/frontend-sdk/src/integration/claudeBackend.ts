import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { once } from 'node:events';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import path from 'node:path';

import { expect } from 'vitest';

import { RestAgentBackend } from '../backend/restBackend';
import { FetchTransport } from '../transport/fetchTransport';
import { findRepoRoot, startBackendServer, waitForAsync } from './harness';

type Scenario = {
  backend: RestAgentBackend;
  agent: string;
  id: string;
  requests: Array<Record<string, any>>;
  inspectCli: () => Promise<Record<string, any>>;
  send: (overrides?: Record<string, any>, prompt?: string, configOverrides?: Record<string, any>) => Promise<{
    prompt: string;
    description: string;
    commandDescription: string;
  }>;
};

export async function withClaudeBackend(scenario: (context: Scenario) => Promise<void>): Promise<void> {
  const root = findRepoRoot(process.cwd());
  const workspace = mkdtempSync(path.join(os.tmpdir(), 'claude-instructions-sdk-'));
  const readPath = path.join(workspace, 'README.md');
  writeFileSync(readPath, 'CLAUDE_INSTRUCTION_SENTINEL\n');
  const shipped = JSON.parse(readFileSync(path.join(root,
    'application/python/agent_terminal_app/default_config/config.json'), 'utf8'));
  const requests: Array<Record<string, any>> = [];
  const upstream = createServer(async (req, res) => {
    if (req.method === 'GET' && /\/models/.test(req.url ?? '')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        object: 'list', has_more: false,
        data: ['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-haiku-5-5',
          'anthropic/claude-sonnet-5.5', 'anthropic/claude-opus-5.5', 'anthropic/claude-haiku-5.5', 'control-model']
          .map((id) => ({
            id, name: id, display_name: id, type: 'model', object: 'model',
            created_at: '2026-01-01T00:00:00Z', context_length: 200000,
            supported_parameters: ['tools'], architecture: { input_modalities: ['text'], output_modalities: ['text'] },
          })),
      }));
      return;
    }
    if (req.method !== 'POST') { res.writeHead(404).end(); return; }
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(Buffer.from(chunk));
    const body = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    requests.push(body);
    const anthropic = /\/messages/.test(req.url ?? '');
    const last = body.messages[body.messages.length - 1];
    const finished = last?.role === 'tool'
      || (Array.isArray(last?.content) && last.content.some((b: any) => b.type === 'tool_result'));
    const tool = JSON.stringify(last?.content).includes('BASH_PROBE') ? 'Bash' : 'Read';
    const args = tool === 'Bash'
      ? { command: "printf 'BEGIN'; printf '%0500d' 0; printf 'END'" }
      : { file_path: readPath };
    const id = `toolu_read_${requests.length}`;
    res.writeHead(200, { 'Content-Type': 'text/event-stream' });
    if (anthropic) {
      const block = finished ? { type: 'text', text: '' }
        : { type: 'tool_use', id, name: tool, input: {} };
      const events = [
        { type: 'message_start', message: { id: `msg_${requests.length}`, type: 'message',
          role: 'assistant', model: body.model, content: [], stop_reason: null,
          usage: { input_tokens: 1, output_tokens: 0 } } },
        { type: 'content_block_start', index: 0, content_block: block },
        { type: 'content_block_delta', index: 0, delta: finished
          ? { type: 'text_delta', text: 'OK' }
          : { type: 'input_json_delta', partial_json: JSON.stringify(args) } },
        { type: 'content_block_stop', index: 0 },
        { type: 'message_delta', delta: { stop_reason: finished ? 'end_turn' : 'tool_use',
          stop_sequence: null }, usage: { output_tokens: 1 } },
        { type: 'message_stop' },
      ];
      res.end(events.map((event) => `event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`).join(''));
    } else {
      const delta = finished ? { role: 'assistant', content: 'OK' }
        : { role: 'assistant', tool_calls: [{ index: 0, id, type: 'function',
          function: { name: tool, arguments: JSON.stringify(args) } }] };
      const events = [
        { id: `chat_${requests.length}`, object: 'chat.completion.chunk', created: 1, model: body.model,
          choices: [{ index: 0, delta, finish_reason: null }] },
        { id: `chat_${requests.length}`, object: 'chat.completion.chunk', created: 1, model: body.model,
          choices: [{ index: 0, delta: {}, finish_reason: finished ? 'stop' : 'tool_calls' }],
          usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } },
      ];
      res.end(events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('') + 'data: [DONE]\n\n');
    }
  });
  upstream.listen(0, '127.0.0.1');
  await once(upstream, 'listening');
  const upstreamUrl = `http://127.0.0.1:${(upstream.address() as AddressInfo).port}`;
  let stop: (() => Promise<void>) | undefined;
  try {
    const mixins = Object.fromEntries([
      'claude_system_message', 'claude_tool_schemas', 'anthropic_model_variants',
      'claude_bash_permissive', 'crystal_lattice_access',
    ].map((key) => [key, shipped.mixins[key]]));
    const env = {
      CONFIG_DIR: path.join(root, 'application/python/agent_terminal_app/default_config'),
      BUILTIN_PLUGINS: path.join(root, 'plugins'),
      PYTHONPATH: ['core/python', 'application/python', 'plugins/claude-tools/src',
        'plugins/tool-compat-shared/src', 'plugins/web-fetch-shared/src', 'plugins/mcp-shared/src',
        'plugins/anthropic-compatible/src', 'plugins/anthropic-auth-app/src',
        'plugins/openrouter/src', 'plugins/feature-system-message/src',
        'plugins/tool-schema-control/src', 'plugins/feature-request-options/src']
        .map((part) => path.join(root, part)).join(path.delimiter),
    };
    const started = await startBackendServer({
      config: {
        mixins,
        plugins: [
          'anthropic_plugins.provider.AnthropicProvider',
          'anthropic_plugins.tools_extension.AnthropicToolsExtension',
          'anthropic_plugins.web_search_extension.AnthropicWebSearchExtension',
          'feature_request_options.request_options_feature.RequestOptionsFeature',
          'tool_schema_control.ToolSchemaControl',
          'openrouter_plugins.openrouter_provider.OpenRouterProvider',
          'openrouter_plugins.openrouter_tools_extension.OpenRouterToolsExtension',
          'feature_system_message.system_message_feature.SystemMessageFeature',
          ...['Read', 'Write', 'Edit', 'Glob', 'Grep', 'Bash', 'TaskStop']
            .map((name) => `claude_tools.Claude${name}Tool`),
        ],
        providers: {
          native: { provider: 'anthropic', mixin_refs: ['anthropic_model_variants'], api_key: 'fixture', base_url: upstreamUrl,
            capabilities: { anthropic_server_web_search: true },
            model: 'claude-sonnet-5-5', timeout: 10, max_retries: 0, working_directory: workspace },
          router: { provider: 'openrouter', api_key: 'fixture', base_url: `${upstreamUrl}/v1`,
            model: 'anthropic/claude-sonnet-5.5', timeout: 10, max_retries: 0, working_directory: workspace },
        },
        agents: {
          native: { provider: 'native', mixin_refs: ['claude_system_message', 'claude_tool_schemas', 'claude_bash_permissive', 'crystal_lattice_access'] },
          router: { provider: 'router', mixin_refs: ['claude_system_message', 'claude_tool_schemas', 'claude_bash_permissive', 'crystal_lattice_access'] },
        },
      },
      env,
    });
    stop = started.stop;
    // The standalone CLI resolves CONFIG_DIR from --config. Give that same
    // temporary configuration the shipped prompt assets used by the server.
    for (const asset of ['system_messages/claude', 'system_messages/helpers', 'TASKS_v7.md']) {
      cpSync(path.join(env.CONFIG_DIR, asset), path.join(path.dirname(started.configPath), asset), { recursive: true });
    }
    const venv = path.join(root, '.venv', 'bin', 'python');
    const python = process.env.PYTHON || (existsSync(venv) ? venv : 'python');
    const backend = new RestAgentBackend({ transport: new FetchTransport({ baseUrl: started.baseUrl }) });
    for (const agent of ['native', 'router']) {
      const { session } = await backend.createSession({ agentId: agent });
      const id = session.session_id;
      const send = async (overrides: Record<string, any> = {}, prompt = 'Read README.md.', configOverrides: Record<string, any> = {}) => {
        const cursor = requests.length;
        if (Object.keys(overrides).length) await backend.patchSessionOverrides(id, overrides);
        await backend.sendMessage(id, { message: { role: 'user', content: prompt }, configOverrides });
        await waitForAsync(async () => {
          const { statuses } = await backend.getSessionRequestStatuses([id]);
          return ['succeeded', 'failed'].includes(String(statuses[0]?.state));
        });
        expect((await backend.getSessionRequestStatuses([id])).statuses[0]?.state).toBe('succeeded');
        const pair = requests.slice(cursor);
        expect(pair).toHaveLength(2);
        const lastResult = pair[1].messages[pair[1].messages.length - 1];
        const content = lastResult.role === 'tool' ? lastResult.content
          : lastResult.content.find((b: any) => b.type === 'tool_result').content;
        const result = Array.isArray(content)
          ? content.map((block: any) => { expect(block.type).toBe('text'); return block.text; }).join('')
          : content;
        expect(typeof result).toBe('string');
        if (prompt === 'BASH_PROBE') {
          expect(result).toHaveLength(160);
          expect(result).toContain('output truncated');
          expect(result.startsWith('BEGIN')).toBe(true);
          expect(result.endsWith('END')).toBe(true);
        } else {
          expect(result).toContain('CLAUDE_INSTRUCTION_SENTINEL');
        }
        const schema = pair[0].tools.find((t: any) => (t.name ?? t.function?.name) === 'Bash');
        const read = pair[0].tools.find((t: any) => (t.name ?? t.function?.name) === 'Read');
        expect((read.input_schema ?? read.function.parameters).properties.allow_large.type).toBe('boolean');
        return { prompt: JSON.stringify(pair[0].system ?? pair[0].messages.filter((m: any) => m.role === 'system')),
          description: schema.description ?? schema.function.description,
          commandDescription: (schema.input_schema ?? schema.function.parameters).properties.command.description };
      };
      const inspectCli = async () => {
        const { stdout } = await promisify(execFile)(python, [
          '-m', 'agent_terminal_app', '--config', started.configPath, '--sessions-dir', started.sessionsRoot,
          'tools', '--session', id, '--format', 'json',
        ], { env: { ...process.env, PYTHONPATH: env.PYTHONPATH }, timeout: 20000 });
        return JSON.parse(stdout);
      };
      await scenario({ backend, agent, id, send, requests, inspectCli });
    }
  } finally {
    await stop?.();
    upstream.closeAllConnections();
    await new Promise<void>((resolve) => upstream.close(() => resolve()));
    rmSync(workspace, { recursive: true, force: true });
  }
}
