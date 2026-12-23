import { expect, it } from 'vitest';
import { withClaudeBackend } from '../claudeBackend';

it('selects shipped Claude instructions and executes tools through both provider adapters', async () => {
  await withClaudeBackend(async ({ agent, send }) => {
    const sonnet = await send();
    expect(sonnet.prompt).toContain('# Harness');
    expect(sonnet.prompt).toContain('IMPORTANT: Avoid');
    expect(sonnet.description).toContain('IMPORTANT: Avoid');
    const opus = await send({ model: agent === 'native' ? 'claude-opus-5-5' : 'anthropic/claude-opus-5.5' });
    expect(opus.prompt).toContain('Do build original games');
    expect(opus.prompt).not.toContain('IMPORTANT: Avoid');
    expect(opus.description).not.toContain('IMPORTANT: Avoid');
    const haiku = await send({ model: agent === 'native' ? 'claude-haiku-5-5' : 'anthropic/claude-haiku-5.5' });
    expect(haiku.prompt).toContain('Ending your turn stops all work');
    const control = await send({ model: 'control-model' });
    expect(control.description).toContain('IMPORTANT: Avoid');
    expect(control.prompt).not.toContain('Do build original games');
    const custom = await send({ tool_schema_overrides: { Bash: { description: 'CUSTOM_COMMAND_GUIDANCE' } } });
    expect(custom.description).toContain('CUSTOM_COMMAND_GUIDANCE');
    const input = await send({ tool_schema_overrides: { Bash: { parameter_descriptions: { command: 'CUSTOM_COMMAND_INPUT' } } } });
    expect(input.commandDescription).toBe('CUSTOM_COMMAND_INPUT');
    await send({ max_output_chars: 160 }, 'BASH_PROBE');
  });
}, 60000);
