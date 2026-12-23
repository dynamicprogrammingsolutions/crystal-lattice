import { expect, it } from 'vitest';
import { SessionSettingsController } from '../../sessionSettings/sessionSettingsController';
import { mergeSessionScopedActionElements } from '../../plugins/actionSources';
import { normalizeActionDisplayForSurface } from '../../plugins/actionDisplayPolicy';
import type { ActionUiElement } from '../../types/plugins';
import { withClaudeBackend } from '../claudeBackend';

it('inspects the actual native and converted tools without saving or making an inference request', async () => {
  await withClaudeBackend(async ({ backend, id, agent, requests, send, inspectCli }) => {
    const model = (name: string) => agent === 'native' ? `claude-${name}-5-5` : `anthropic/claude-${name}-5.5`;
    const actions = mergeSessionScopedActionElements({
      applicationActions: (await backend.getSessionApplicationUiSchema(id)).filter(
        (el): el is ActionUiElement => el.ui_type === 'session_action',
      ),
      uiSchemaElements: await backend.getSessionUiSchema(id),
      uiType: 'session_action',
    });
    const action = actions.find(el => el.id === 'inspect_tools');
    if (!action) throw new Error('Missing Inspect tools session action');
    expect(action).toMatchObject({ plugin: 'tool_schema_control', action_owner: 'feature' });
    const inspect = async () => {
      const before = await backend.getSessionSummary(id);
      const history = (await backend.listMessages(id)).messages;
      const count = requests.length;
      const reply = await backend.executeSessionAction({
        sessionId: id, pluginId: action.plugin, actionId: action.action_id, actionOwner: action.action_owner, inputs: {},
      });
      if (reply.status !== 'ok') throw new Error(JSON.stringify(reply));
      for (const host of ['mobile', 'desktop'] as const) {
        const display = normalizeActionDisplayForSurface({ display: reply.result.display, host, surface: 'session_action' });
        expect(display).toMatchObject({ presentation: 'modal', format: 'text', title: 'Tool schemas' });
        expect(display?.body).toMatch(/^tools:/);
        if (reply.result.data.provider_tools.length) {
          expect(display?.body).toContain('name: Bash');
          expect(display?.body).toContain('description: |');
          expect(display?.body).toContain(agent === 'native' ? 'input_schema:' : 'parameters:');
        } else {
          expect(display?.body).toContain('tools: []');
        }
      }
      expect(requests.length).toBe(count);
      expect((await backend.getSessionSummary(id)).modified).toBe(before.modified);
      expect((await backend.listMessages(id)).messages).toEqual(history);
      expect(reply.result.mutations?.updated_session_ids).toEqual([]);
      return reply.result.data;
    };
    const previewAndSend = async () => {
      const data = await inspect();
      const start = requests.length;
      const result = await send();
      expect(data.provider_tools).toEqual(requests[start].tools);
      return { data, ...result };
    };
    const initial = await previewAndSend();
    expect(initial.description).toContain('IMPORTANT: Avoid');
    const pinned = 'Literal {{CWD_BEHAVIOR}} and ${env:NOT_A_SETTING}';
    await backend.patchSessionOverrides(id, {
      model: model('opus'), bash_cwd_persistence: false, max_output_chars: 25000,
      enable_anthropic_server_web_search: true,
      tool_schema_overrides: { Bash: { parameter_descriptions: { command: pinned } }, Glob: { enabled: false } },
    });
    const controller = new SessionSettingsController({ backend, cacheKey: id, sessionId: id });
    try {
      await controller.load();
      const { baseConfig, effectiveConfig, error } = controller.getSnapshot();
      expect(error).toBeNull();
      expect(baseConfig.tool_schema_defaults.Bash.description.$variants).toBeDefined();
      expect(Object.keys(effectiveConfig.tool_schema_defaults)).toEqual(['Bash']);
      expect(effectiveConfig.$variants).toBeUndefined();
      expect(effectiveConfig.tool_schema_defaults.Bash.description).toContain('25000 characters');
      const beforeCli = await backend.getSessionSummary(id);
      const count = requests.length;
      const cli = await inspectCli();
      expect(requests.length).toBe(count);
      expect((await backend.getSessionSummary(id)).modified).toBe(beforeCli.modified);
      const opus = await previewAndSend();
      expect(cli.provider_tools).toEqual(opus.data.provider_tools);
      expect(opus.description).toEqual(effectiveConfig.tool_schema_defaults.Bash.description);
      expect(opus.commandDescription).toBe(pinned);
      expect(opus.description).not.toContain('IMPORTANT: Avoid');
      expect(opus.prompt).toContain('Do build original games');
      expect(opus.prompt).toContain('does not persist');
      expect(opus.description).toContain('does not persist');
      const rows = opus.data.tools as Array<Record<string, any>>;
      const read = rows.find(t => t.tool_name === 'Read');
      expect(read?.effective).toEqual(read?.contributed);
      expect(read?.sources).toEqual({});
      expect(rows.find(t => t.tool_name === 'Glob')?.advertised).toBe(false);
      expect(rows.find(t => t.tool_name === 'Bash')?.sources['parameter_descriptions.command']).toBe('tool_schema_overrides');
      if (agent === 'native') {
        expect(rows.find(t => t.tool_name === 'web_search')).toMatchObject({ advertised: true, editable: false });
        await backend.patchSessionOverrides(id, { tool_schema_overrides: { web_search: { enabled: false } } });
        const gated = await previewAndSend();
        expect(gated.data.provider_tools.some((t: any) => t.name === 'web_search')).toBe(false);
      }
      await backend.patchSessionOverrides(id, { model: model('haiku') });
      await backend.deleteSessionOverride(id, 'tool_schema_overrides');
      const haiku = await previewAndSend();
      expect(haiku.commandDescription).toBe(initial.commandDescription);
      expect(haiku.prompt).toContain('Ending your turn stops all work');
      expect(haiku.prompt).not.toContain('Do build original games');
      if (agent === 'native') {
        const definitions = haiku.data.provider_tools.filter((t: any) => ['Bash', 'Read'].includes(t.name));
        await backend.patchSessionOverrides(id, {
          request_options: { extra_body: { tools: [...definitions, { name: 'Provided', input_schema: { type: 'object', properties: {} } }] } },
          tool_schema_overrides: { Provided: { description: 'From extra_body' } },
        });
        const supplied = await previewAndSend();
        expect(supplied.data.provider_tools.find((t: any) => t.name === 'Provided').description).toBe('From extra_body');
        await backend.deleteSessionOverride(id, 'request_options');
        await backend.deleteSessionOverride(id, 'tool_schema_overrides');
      }
      await backend.patchSessionOverrides(id, { disable_all_tools: true });
      const disabled = await inspect();
      expect(disabled.provider_tools).toEqual([]);
      await backend.deleteSessionOverride(id, 'disable_all_tools');
      const oneOff = await send({}, 'Read README.md.', { model: model('sonnet'), max_output_chars: 4200 });
      expect(oneOff.description).toContain('4200 characters');
      expect(oneOff.prompt).not.toContain('Ending your turn stops all work');
      expect((await backend.getSessionEffectiveConfig(id)).model).toBe(model('haiku'));
      const messages = (await backend.listMessages(id)).messages;
      expect(messages.filter(m => m.message.role === 'system')).toHaveLength(1);
      expect(messages[0].message.content).toContain('{{CLAUDE_INSTRUCTIONS}}');
      await backend.appendMessage(id, { role: 'system', content: 'USER_SYSTEM_SENTINEL' });
      const user = await send({ model: model('sonnet') });
      expect(user.prompt).toContain('USER_SYSTEM_SENTINEL');
    } finally {
      controller.dispose();
    }
  });
}, 90000);
