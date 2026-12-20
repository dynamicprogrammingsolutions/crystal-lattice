import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, it } from 'vitest';

import {
  DEFAULT_TEXT_BASES,
  HEADING_SCALES,
  TEXT_ROLES,
  THEME_TEXT_STEP_NAMES,
  extendTextRoles,
  renderTypographyCss,
  resolveTextRoles,
  textBaseVariableName,
  textSizeVariableName,
} from './typography';

const stylesheet = readFileSync(resolve(process.cwd(), 'src/styles/typography.css'), 'utf8');

function sizesAt(
  bases: Record<'ui' | 'content', number>,
  scale?: Parameters<typeof resolveTextRoles>[2],
) {
  const resolved = resolveTextRoles(TEXT_ROLES, bases, scale);
  return Object.fromEntries(
    Object.entries(resolved).map(([role, value]) => [
      role,
      `${value.fontSize}/${value.lineHeight}`,
    ]),
  );
}

it('the generated stylesheet is the table, as of now', () => {
  // A failure means the table changed and `npm run generate:typography` was not run.
  expect(stylesheet).toBe(renderTypographyCss());
});

it('every role has a size and a line height that follow one of the bases', () => {
  const roles = Object.keys(TEXT_ROLES);
  expect(roles.length).toBeGreaterThan(THEME_TEXT_STEP_NAMES.length);
  for (const definition of Object.values(TEXT_ROLES)) {
    expect(['ui', 'content']).toContain(definition.base);
  }
  for (const role of roles) {
    const resolved = resolveTextRoles()[role];
    expect(resolved.fontSize, role).toBeGreaterThan(0);
    expect(resolved.lineHeight, role).toBeGreaterThanOrEqual(resolved.fontSize);
  }
});

it('the ten steps have their reference values at the default bases', () => {
  expect(DEFAULT_TEXT_BASES).toEqual({ ui: 14, content: 15 });
  expect(sizesAt(DEFAULT_TEXT_BASES)).toMatchObject({
    tiny: '11/15',
    small: '12/17',
    secondary: '13/18',
    normal: '14/20',
    message: '15/21',
    large: '16/22',
    title: '18/24',
    screenTitle: '24/30',
    display: '28/34',
    code: '14/19',
  });
});

it('the Markdown roles have the values of the shared React Native tables at the default bases', () => {
  expect(sizesAt(DEFAULT_TEXT_BASES)).toMatchObject({
    markdownBody: '15/20',
    markdownH1: '32/38',
    markdownH2: '24/29',
    markdownH3: '18/23',
    markdownH4: '15/21',
    markdownH5: '15/21',
    markdownH6: '15/21',
  });
});

it('every text follows its base', () => {
  expect(sizesAt({ ui: 16, content: 18 })).toMatchObject({
    tiny: '13/17',
    small: '14/19',
    secondary: '15/20',
    normal: '16/22',
    message: '18/24',
    title: '20/26',
    code: '17/22',
    // The multiple is 2.1333, an approximation of 32 / 15.
    markdownH1: '38.399/44.399',
  });
});

it('message text takes the content base and the other text the interface base, each alone', () => {
  const editorLarger = sizesAt({ ui: 13, content: 14 });
  expect(editorLarger.message).toBe('14/20');
  expect(editorLarger.normal).toBe('13/19');
  expect(editorLarger.code).toBe('13/18');
});

it('the smallest steps do not go below a readable size', () => {
  expect(sizesAt({ ui: 12, content: 12 })).toMatchObject({ tiny: '10/14', small: '11/16' });
});

it('a heading scale is named or given, and the headings follow it', () => {
  expect(Object.keys(HEADING_SCALES)).toEqual(['normal', 'flat']);
  expect(HEADING_SCALES.normal).toHaveLength(6);
  expect(sizesAt(DEFAULT_TEXT_BASES, 'flat')).toMatchObject({
    markdownH1: '22.5/28.5',
    markdownH2: '19.5/24.5',
    markdownH6: '13.5/19.5',
  });
  expect(sizesAt(DEFAULT_TEXT_BASES, [1, 1, 1, 1, 1, 1]).markdownH1).toBe('15/21');
});

it('a role is added to the table without changing anything else', () => {
  const roles = extendTextRoles(TEXT_ROLES, {
    footnote: { base: 'content', size: { offset: -5, min: 9 }, lineHeight: { plus: 3 } },
  });
  expect(resolveTextRoles(roles).footnote).toEqual({ fontSize: 10, lineHeight: 13 });
  expect(resolveTextRoles(roles).tiny).toEqual(resolveTextRoles().tiny);
  const css = renderTypographyCss(roles);
  expect(css).toContain(
    '--cl-font-size-footnote: max(calc(var(--cl-font-size-content-base) - 5px), 9px);',
  );
  expect(css).toContain('--text-cl-footnote: var(--cl-font-size-footnote);');
});

it('a size refers to its base, and a line height to the size', () => {
  expect(stylesheet).toContain(`--cl-font-size-normal: var(${textBaseVariableName('ui')});`);
  expect(stylesheet).toContain(`--cl-font-size-message: var(${textBaseVariableName('content')});`);
  expect(stylesheet).toContain(
    `--cl-line-height-message: calc(var(${textSizeVariableName('message')}) + 6px);`,
  );
});

it('the roles are declared wherever a base or a heading scale can be set', () => {
  // A custom property that refers to another is resolved where it is declared,
  // so a base set below the root must find the roles declared on its element.
  expect(stylesheet).toMatch(/:root,\n\[data-cl-typography\] \{[^}]*--cl-font-size-ui-base: 14px;/);
  expect(stylesheet).toMatch(
    /:root,\n\[data-cl-typography\],\n\[data-cl-heading-scale='normal'\] \{[^}]*--cl-font-size-markdown-h1:/,
  );
  expect(stylesheet).toMatch(
    /\[data-cl-heading-scale='flat'\] \{[^}]*--cl-heading-scale-h1: 1\.5;[^}]*--cl-font-size-markdown-h1:/,
  );
});

it('every role has a style utility with its line height, and the framework text sizes follow the roles', () => {
  const utilities = stylesheet.slice(stylesheet.indexOf('@theme inline'));
  for (const role of Object.keys(TEXT_ROLES)) {
    expect(utilities, role).toContain(
      `--text-cl-${role.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)}: var(${textSizeVariableName(role)});`,
    );
  }
  expect(utilities).toContain('--text-sm: var(--cl-font-size-normal);');
  expect(utilities).toContain('--text-xs: var(--cl-font-size-small);');
  expect(utilities).toContain('--text-base: var(--cl-font-size-large);');
  expect(utilities).toContain('--font-mono: var(--cl-font-family-code);');
});
