/**
 * Keeps one instance of something that lives until it is disposed. A second
 * request returns the instance that exists, instead of making another.
 */
export interface DisposableResource {
  onDidDispose(callback: () => void): unknown;
}

export function oneAtATime<T extends DisposableResource>(create: () => T): () => T {
  let current: T | null = null;
  return () => {
    if (current) {
      return current;
    }
    const created = create();
    created.onDidDispose(() => {
      if (current === created) {
        current = null;
      }
    });
    current = created;
    return created;
  };
}
