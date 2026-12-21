// Words the window uses, and the one transformation it makes itself.

import type { WorkspaceAction } from './api';

/** An action as the user reads it. */
export function actionLabel(action: WorkspaceAction): string {
  switch (action) {
    case 'start':
      return 'Start';
    case 'stop':
      return 'Stop';
    case 'restart':
      return 'Restart';
    case 'copy_address':
      return 'Copy address';
    case 'logs':
      return 'Logs';
    case 'connect':
      return 'Connect…';
    case 'reinstall':
      return 'Reinstall the service';
    case 'remove':
      return 'Remove…';
  }
}

/**
 * Turns a folder's name into a service name: 1 to 64 lowercase letters,
 * digits, dots, or hyphens, starting and ending with a letter or digit, which
 * is what `crystal-lattice service install --name` accepts. Returns null when
 * nothing is left to work with.
 */
export function slugify(text: string): string | null {
  const slug = text
    // "é" becomes "e", so a name with accents keeps its letters.
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9.]+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, '')
    .slice(0, 64)
    .replace(/[^a-z0-9]+$/g, '');
  return slug.length > 0 ? slug : null;
}

/** The last part of a folder path. */
export function folderName(folder: string): string {
  const parts = folder.split(/[\\/]/).filter((part) => part.length > 0);
  return parts.length > 0 ? parts[parts.length - 1] : '';
}

/** Reads a port, or explains why the text is not one. Empty means none. */
export function parsePort(text: string): number | null | string {
  const trimmed = text.trim();
  if (trimmed === '') {
    return null;
  }
  if (!/^\d+$/.test(trimmed)) {
    return 'A port is a number.';
  }
  const port = Number(trimmed);
  if (port < 1 || port > 65535) {
    return 'A port is between 1 and 65535.';
  }
  return port;
}
