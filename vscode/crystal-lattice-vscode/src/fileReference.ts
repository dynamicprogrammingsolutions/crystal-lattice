/**
 * Opens a file reference of a message in VS Code.
 *
 * The logic is kept apart from the calls to VS Code, so that it is tested
 * with a host of the test's own. By default only a file inside the workspace
 * opens: a message can contain anything.
 */

export interface FileReference {
  readonly path: string;
  readonly line?: number;
  readonly column?: number;
  readonly byNameOnly: boolean;
}

export type FileReferenceOutcome =
  'opened' | 'not-found' | 'outside-workspace' | 'not-opened' | 'cancelled';

/** What VS Code is asked for, as the calls the extension makes. */
export interface ReferenceHost {
  /** The folders of the workspace, as absolute paths. */
  workspaceFolders(): readonly string[];
  /** True when a file is at an absolute path. */
  exists(absolutePath: string): Promise<boolean>;
  /** The absolute paths of the files of the workspace with a name. */
  findByName(name: string): Promise<readonly string[]>;
  /** Shows a file, and places the cursor where the reference says. */
  open(absolutePath: string, line?: number, column?: number): Promise<void>;
  /** Asks which of several files was meant. Returns the index, or undefined when none was chosen. */
  choose(title: string, absolutePaths: readonly string[]): Promise<number | undefined>;
  /** The home directory of the user, for a path that starts with `~`. */
  homeDirectory(): string;
}

function isAbsolute(path: string): boolean {
  return path.startsWith('/') || path.startsWith('~') || /^[A-Za-z]:[\\/]/.test(path);
}

/** True for an absolute path that is inside one of the folders. */
export function isInside(path: string, folders: readonly string[]): boolean {
  return folders.some((folder) => {
    const root = folder.replace(/\/+$/, '');
    return path === root || path.startsWith(`${root}/`);
  });
}

/** The home directory stands for `~`; separators become `/`, since a reference may be written on another platform. */
function normalize(path: string, home: string): string {
  const expanded = path.startsWith('~') ? path.replace(/^~(?=$|\/)/, home) : path;
  return expanded.replace(/\\/g, '/');
}

export async function openReference(
  reference: FileReference,
  host: ReferenceHost,
): Promise<FileReferenceOutcome> {
  const folders = host.workspaceFolders().map((folder) => normalize(folder, host.homeDirectory()));
  const candidates: string[] = [];

  if (isAbsolute(reference.path)) {
    const absolute = normalize(reference.path, host.homeDirectory());
    if (!isInside(absolute, folders)) {
      return 'outside-workspace';
    }
    candidates.push(absolute);
  } else if (!reference.byNameOnly) {
    // A relative path is against each folder of the workspace.
    const relative = reference.path.replace(/\\/g, '/');
    candidates.push(...folders.map((folder) => `${folder}/${relative}`));
  } else {
    const named = await host.findByName(reference.path);
    if (named.length === 0) {
      return 'not-found';
    }
    if (named.length === 1) {
      candidates.push(named[0]);
    } else {
      const chosen = await host.choose(`Open which ${reference.path}?`, named);
      if (chosen === undefined) {
        return 'cancelled';
      }
      candidates.push(named[chosen]);
    }
  }

  for (const candidate of candidates) {
    if (await host.exists(candidate)) {
      await host.open(candidate, reference.line, reference.column);
      return 'opened';
    }
  }
  return 'not-found';
}
