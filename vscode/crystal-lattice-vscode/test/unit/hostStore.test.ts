import { describe, expect, it } from 'vitest';

import { createHostStore } from '../../src/hostStore';

/** State as VS Code keeps it: values by key, and an update that is forgotten when it is undefined. */
function createDurableState() {
  const values = new Map<string, unknown>();
  const updates: Array<[string, unknown]> = [];
  return {
    values,
    updates,
    state: {
      get: <T>(key: string): T | undefined => values.get(key) as T | undefined,
      update: async (key: string, value: unknown) => {
        updates.push([key, value]);
        if (value === undefined) {
          values.delete(key);
        } else {
          values.set(key, value);
        }
      },
    },
  };
}

describe('the host store', () => {
  it('reads and writes the shared storage under its own prefix', async () => {
    const durable = createDurableState();
    const store = createHostStore(durable.state);

    expect(await store.get('connections')).toBeNull();

    await store.set('connections', '[]');
    expect(durable.values.get('keyValue.connections')).toBe('[]');
    expect(await store.get('connections')).toBe('[]');

    await store.delete('connections');
    expect(await store.get('connections')).toBeNull();
    expect(durable.updates).toEqual([
      ['keyValue.connections', '[]'],
      ['keyValue.connections', undefined],
    ]);
  });

  it('leaves other state of the extension alone', () => {
    const durable = createDurableState();
    durable.values.set('somethingElse', 'kept');
    const store = createHostStore(durable.state);

    return store.delete('somethingElse').then(() => {
      expect(durable.values.get('somethingElse')).toBe('kept');
    });
  });
});
