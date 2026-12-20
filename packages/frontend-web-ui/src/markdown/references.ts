import type { FileReference } from './types';

/** A link target that is a web link. */
export function isWebUrl(target: string): boolean {
  return /^(?:https?:|mailto:)/i.test(target.trim());
}

const POSITION = /:(\d+)(?::(\d+))?$/;
const LINE_FRAGMENT = /#L(\d+)(?:C(\d+))?$/i;

const validPosition = (value: number | undefined): boolean =>
  value === undefined || (Number.isInteger(value) && value >= 1);

/**
 * Reads a file reference from the target of a link or from inline code: the
 * path, and a position after it if there is one (`path:42`, `path:42:7`,
 * `path#L42`).
 *
 * This only parses. What counts as a file is the shell's decision: a path
 * with no directory part is taken only when it matches `fileName`, the
 * shell's pattern for a file name alone.
 *
 * Returns null for what is not a reference.
 */
export function parseFileReference(target: string, fileName?: RegExp): FileReference | null {
  let path = target.trim();
  if (path === '' || /\s/.test(path) || path.includes('://') || path.startsWith('#')) {
    return null;
  }

  let line: number | undefined;
  let column: number | undefined;
  const fragment = LINE_FRAGMENT.exec(path);
  const position = fragment && fragment.index > 0 ? fragment : POSITION.exec(path);
  // A colon that ends a drive letter, as in `C:\`, is no position.
  const isDriveColon = position !== null && position.index === 1 && /^[A-Za-z]$/.test(path);
  if (position && position.index > 0 && !isDriveColon) {
    line = Number(position[1]);
    column = position[2] === undefined ? undefined : Number(position[2]);
    path = path.slice(0, position.index);
  }

  if (path === '' || /[\\/]$/.test(path)) {
    return null;
  }
  const byNameOnly = !/[\\/]/.test(path);
  if (byNameOnly && !(fileName?.test(path) ?? false)) {
    return null;
  }
  if (!validPosition(line) || !validPosition(column)) {
    return null;
  }
  return {
    path,
    ...(line === undefined ? {} : { line }),
    ...(column === undefined ? {} : { column }),
    byNameOnly,
  };
}

/** A reference as it was written, with its position: for a title, and for the clipboard. */
export function referenceText(reference: FileReference): string {
  const position =
    reference.line === undefined
      ? ''
      : `:${reference.line}${reference.column === undefined ? '' : `:${reference.column}`}`;
  return `${reference.path}${position}`;
}

/** A stretch of prose with the file paths in it, each whole match of a pattern. */
export function splitProseReferences(
  text: string,
  pattern: RegExp,
): Array<string | { text: string }> {
  const parts: Array<string | { text: string }> = [];
  let end = 0;
  for (const match of text.matchAll(pattern)) {
    const start = match.index;
    if (start > end) {
      parts.push(text.slice(end, start));
    }
    parts.push({ text: match[0] });
    end = start + match[0].length;
  }
  if (end < text.length) {
    parts.push(text.slice(end));
  }
  return parts;
}
