import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

// The shared theme's tokens, read from the file the shared UI keeps them in.
const tokens = readFileSync(
  fileURLToPath(
    new URL('../../../../packages/frontend-web-ui/src/styles/tokens.css', import.meta.url),
  ),
  'utf8',
);
const mapping = readFileSync(fileURLToPath(new URL('./theme.css', import.meta.url)), 'utf8');

/** Every color role the shared theme declares. Typography steps are not colors. */
const colorRoles = Array.from(
  tokens.slice(0, tokens.indexOf('--cl-font-size-tiny')).matchAll(/--cl-[a-z-]+(?=:)/g),
  (match) => match[0].replace(/^--cl-/, ''),
);
// The box padding is declared with the colors but is a length, not a color.
const NON_COLOR_ROLES = ['box-padding'];
const mappedRoles = new Set(
  Array.from(mapping.matchAll(/^\s+--cl-([a-z-]+):/gm)).map((match) => match[1]),
);

describe('the VS Code theme mapping', () => {
  it('is applied only when the page carries the marker class', () => {
    expect(mapping).toMatch(/:root\.crystal-lattice-vscode-theme \{/);
  });

  it('maps exactly the roles that have a VS Code counterpart', () => {
    expect([...mappedRoles].sort()).toEqual(
      [
        'background',
        'background-alt',
        'surface',
        'surface-alt',
        'text',
        'text-secondary',
        'text-muted',
        'primary',
        'text-on-primary',
        'primary-muted',
        'danger',
        'danger-muted',
        'border',
        'divider',
        'bubble-user-bg',
        'bubble-user-text',
        'bubble-system-border',
        'bubble-tool-bg',
        'inline-code-bg',
        'code-block-bg',
      ].sort(),
    );
  });

  it('accounts for every color role of the shared theme', () => {
    // A role that is neither mapped nor listed here is new: decide how it follows the theme.
    const keptFromTheSharedTheme = [
      'success',
      'success-muted',
      'highlight',
      'warning',
      'warning-muted',
      'notification',
      'notification-muted',
      'message',
      'modal-backdrop',
      'nav-bar-bg',
      'nav-bar-border',
      'nav-icon-active',
      'nav-icon-inactive',
    ];
    const colors = colorRoles.filter((role) => !NON_COLOR_ROLES.includes(role));
    expect(colors.length).toBe(mappedRoles.size + keptFromTheSharedTheme.length);
    for (const role of colors) {
      expect(mappedRoles.has(role) || keptFromTheSharedTheme.includes(role)).toBe(true);
    }
  });

  it('derives every mapped role from a VS Code color', () => {
    const declarations = mapping.match(/^\s+--cl-[a-z-]+: [^;]+;/gm) ?? [];
    for (const declaration of declarations) {
      expect(declaration).toContain('var(--vscode-');
    }
  });
});
