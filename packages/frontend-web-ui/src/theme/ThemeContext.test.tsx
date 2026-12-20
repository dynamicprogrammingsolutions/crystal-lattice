import { cleanup, render } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';

import { ThemeProvider, typographyStyle } from './ThemeContext';
import { cssVariableTheme, referenceLightTheme } from './theme';
import { TEXT_FONT_FAMILIES, resolveTextRoles } from './typography';

afterEach(cleanup);

const probe = <span data-testid="probe">text</span>;

function containerOf(ui: ReturnType<typeof render>) {
  return ui.container;
}

it('a theme of references adds no element', () => {
  const ui = render(<ThemeProvider>{probe}</ThemeProvider>);
  expect(containerOf(ui).firstElementChild).toBe(ui.getByTestId('probe'));
  expect(typographyStyle(cssVariableTheme.typography)).toBeUndefined();
});

it('the reference theme sets the values of every role, since they are lengths and not references', () => {
  const style = typographyStyle(referenceLightTheme.typography);
  const resolved = resolveTextRoles();
  for (const [role, value] of Object.entries(resolved)) {
    expect(
      style?.[`--cl-font-size-${role.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)}`],
      role,
    ).toBe(`${value.fontSize}px`);
  }
});

it('a role that a theme adds is set without touching a component', () => {
  const ui = render(
    <ThemeProvider
      theme={{
        ...referenceLightTheme,
        typography: {
          ...referenceLightTheme.typography,
          fontSize: { ...referenceLightTheme.typography.fontSize, footnote: 9 },
          lineHeight: { ...referenceLightTheme.typography.lineHeight, footnote: 12 },
        },
      }}
    >
      <span data-testid="note" style={{ fontSize: 'var(--cl-font-size-footnote)' }}>
        note
      </span>
    </ThemeProvider>,
  );
  const carrier = containerOf(ui).firstElementChild as HTMLElement;
  expect(carrier.hasAttribute('data-cl-typography')).toBe(true);
  expect(carrier.style.getPropertyValue('--cl-font-size-footnote')).toBe('9px');
  expect(carrier.style.getPropertyValue('--cl-line-height-footnote')).toBe('12px');
  expect(ui.getByTestId('note')).toBeTruthy();
});

it('a base that a theme sets is set on the element that carries the roles', () => {
  const style = typographyStyle({
    ...referenceLightTheme.typography,
    bases: { ui: 20, content: 'var(--vscode-editor-font-size)' },
  });
  expect(style?.['--cl-font-size-ui-base']).toBe('20px');
  expect(style?.['--cl-font-size-content-base']).toBeUndefined();
});

it('a font family that a theme sets is written; a reference is left to the page', () => {
  expect(typographyStyle(referenceLightTheme.typography)?.['--cl-font-family-code']).toBe(
    TEXT_FONT_FAMILIES.code,
  );
  expect(typographyStyle(cssVariableTheme.typography)?.['--cl-font-family-code']).toBeUndefined();
});

it('a heading scale is named on the element, or given as six multiples', () => {
  const named = render(
    <ThemeProvider
      theme={{
        ...referenceLightTheme,
        typography: { ...referenceLightTheme.typography, headingScale: 'flat' },
      }}
    >
      {probe}
    </ThemeProvider>,
  );
  const carrier = containerOf(named).firstElementChild as HTMLElement;
  expect(carrier.getAttribute('data-cl-heading-scale')).toBe('flat');

  cleanup();

  const given = typographyStyle({
    ...referenceLightTheme.typography,
    headingScale: [1, 1, 1, 1, 0.9, 0.9],
  });
  expect(given?.['--cl-heading-scale-h1']).toBe('1');
  expect(given?.['--cl-heading-scale-h6']).toBe('0.9');
});
