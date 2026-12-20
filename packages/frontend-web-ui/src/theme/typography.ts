/**
 * The text roles of the Crystal Lattice DOM UI, as one table.
 *
 * Every role has a size and a line height. A size follows one of the two
 * bases by a short rule, and a line height follows the size. A platform sets
 * the bases from what its host offers, and every text follows. A role is
 * added by adding a row here: nothing else changes.
 *
 * `scripts/generate-typography.mjs` writes `src/styles/typography.css` from
 * this table, and a test fails when that file is out of date.
 *
 * The first ten roles are the text steps of the React Native `Theme`
 * (`packages/frontend-rn-components/src/theme.ts`), with the same names and
 * the same values at the default bases. The Markdown roles follow the
 * `content` base.
 *
 * This module imports nothing: the generator reads it without a bundler.
 */

/** The bases of the text sizes. `ui` is for the text around the content; `content` for message and Markdown text. */
export type TextBase = 'ui' | 'content';

/** The default bases, in CSS pixels. At these, every role has its reference value. */
export const DEFAULT_TEXT_BASES: Readonly<Record<TextBase, number>> = { ui: 14, content: 15 };

/** The font families, each a role of its own. */
export type TextFontFamily = 'ui' | 'code';

export const TEXT_FONT_FAMILIES: Readonly<Record<TextFontFamily, string>> = {
  ui: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", "Noto Sans", Arial, sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Segoe UI Symbol", "Noto Color Emoji"',
  code: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace',
};

/** How a role's size follows its base. */
export type TextSizeRule =
  /** The base plus or minus a number of pixels, not below `min`. */
  | { readonly offset: number; readonly min?: number }
  /** The base times a number. */
  | { readonly factor: number }
  /** The base times one multiple of the heading scale in use. */
  | { readonly heading: number };

/** How a role's line height follows its size. */
export type TextLineHeightRule = { readonly plus: number } | { readonly factor: number };

export interface TextRole {
  readonly base: TextBase;
  readonly size: TextSizeRule;
  readonly lineHeight: TextLineHeightRule;
}

/** Every role by name. The set is open: a name is added to the table, not to a component. */
export type TextRoles = Readonly<Record<string, TextRole>>;

/**
 * Six multiples of the `content` base, one per Markdown heading. A normal
 * scale, which is the default, and a flatter one for a UI, or a user, that
 * needs smaller headings.
 */
export const HEADING_SCALES = {
  normal: [2.1333, 1.6, 1.2, 1, 1, 1],
  flat: [1.5, 1.3, 1.15, 1, 0.95, 0.9],
} as const satisfies Record<string, readonly number[]>;

export type HeadingScaleName = keyof typeof HEADING_SCALES;

/** A named scale, or six multiples of the `content` base. */
export type HeadingScale = HeadingScaleName | readonly number[];

/** The ten roles that every Crystal Lattice frontend has. */
export const THEME_TEXT_STEP_NAMES = [
  'tiny',
  'small',
  'secondary',
  'normal',
  'message',
  'large',
  'title',
  'screenTitle',
  'display',
  'code',
] as const;

export type ThemeTextStep = (typeof THEME_TEXT_STEP_NAMES)[number];

const ui = (size: TextSizeRule, lineHeight: TextLineHeightRule): TextRole => ({
  base: 'ui',
  size,
  lineHeight,
});

const content = (size: TextSizeRule, lineHeight: TextLineHeightRule): TextRole => ({
  base: 'content',
  size,
  lineHeight,
});

const headingRole = (heading: number, plus: number): TextRole => content({ heading }, { plus });

/**
 * The table. A role's reference values are what its rules give at the
 * default bases.
 */
export const TEXT_ROLES: TextRoles = {
  tiny: ui({ offset: -3, min: 10 }, { plus: 4 }),
  small: ui({ offset: -2, min: 11 }, { plus: 5 }),
  secondary: ui({ offset: -1 }, { plus: 5 }),
  normal: ui({ offset: 0 }, { plus: 6 }),
  message: content({ offset: 0 }, { plus: 6 }),
  large: ui({ offset: 2 }, { plus: 6 }),
  title: ui({ offset: 4 }, { plus: 6 }),
  screenTitle: ui({ offset: 10 }, { plus: 6 }),
  display: ui({ offset: 14 }, { plus: 6 }),
  code: content({ offset: -1 }, { plus: 5 }),
  markdownBody: content({ offset: 0 }, { plus: 5 }),
  markdownH1: headingRole(0, 6),
  markdownH2: headingRole(1, 5),
  markdownH3: headingRole(2, 5),
  markdownH4: headingRole(3, 6),
  markdownH5: headingRole(4, 6),
  markdownH6: headingRole(5, 6),
} satisfies TextRoles & Record<ThemeTextStep, TextRole>;

/** Adds roles to a table, or replaces a role's rule. The table given is not changed. */
export function extendTextRoles(roles: TextRoles, additions: TextRoles): TextRoles {
  return { ...roles, ...additions };
}

export function toKebabCase(name: string): string {
  return name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`);
}

/** The CSS custom property that carries a base, for example `--cl-font-size-ui-base`. */
export function textBaseVariableName(base: TextBase): string {
  return `--cl-font-size-${base}-base`;
}

/** The CSS custom property that carries a font family, for example `--cl-font-family-code`. */
export function textFontFamilyVariableName(family: TextFontFamily): string {
  return `--cl-font-family-${family}`;
}

/** The CSS custom property that carries a role's size, for example `--cl-font-size-message`. */
export function textSizeVariableName(role: string): string {
  return `--cl-font-size-${toKebabCase(role)}`;
}

/** The CSS custom property that carries a role's line height, for example `--cl-line-height-message`. */
export function textLineHeightVariableName(role: string): string {
  return `--cl-line-height-${toKebabCase(role)}`;
}

/** One multiple of a heading scale, by its zero-based position. */
export function headingMultiple(scale: HeadingScale, heading: number): number {
  const multiples = typeof scale === 'string' ? HEADING_SCALES[scale] : scale;
  const value = multiples[heading];
  if (value === undefined) {
    throw new Error(`The heading scale has no multiple for heading ${heading + 1}.`);
  }
  return value;
}

/** A resolved length, in CSS pixels, is exact to a thousandth. */
function roundLength(value: number): number {
  return Math.round(value * 1000) / 1000;
}

/** A role's size, in CSS pixels, at a base and a heading scale. */
export function resolveTextSize(rule: TextSizeRule, base: number, scale: HeadingScale): number {
  if ('offset' in rule) {
    return roundLength(Math.max(base + rule.offset, rule.min ?? -Infinity));
  }
  if ('factor' in rule) {
    return roundLength(base * rule.factor);
  }
  return roundLength(base * headingMultiple(scale, rule.heading));
}

/** A role's line height, in CSS pixels, at a size. */
export function resolveTextLineHeight(rule: TextLineHeightRule, size: number): number {
  return roundLength('plus' in rule ? size + rule.plus : size * rule.factor);
}

/**
 * Every role's size and line height, in CSS pixels, at the given bases and
 * heading scale. With none given, the values are the reference values.
 */
export function resolveTextRoles(
  roles: TextRoles = TEXT_ROLES,
  bases: Readonly<Record<TextBase, number>> = DEFAULT_TEXT_BASES,
  scale: HeadingScale = 'normal',
): Record<string, { fontSize: number; lineHeight: number }> {
  return Object.fromEntries(
    Object.entries(roles).map(([role, definition]) => {
      const fontSize = resolveTextSize(definition.size, bases[definition.base], scale);
      return [
        role,
        { fontSize, lineHeight: resolveTextLineHeight(definition.lineHeight, fontSize) },
      ];
    }),
  );
}

function formatNumber(value: number): string {
  return String(Number(value.toFixed(4)));
}

function sizeExpression(rule: TextSizeRule, baseVariable: string, scaleVariable: string): string {
  if ('offset' in rule) {
    let sum = `var(${baseVariable})`;
    if (rule.offset < 0) {
      sum = `calc(var(${baseVariable}) - ${-rule.offset}px)`;
    } else if (rule.offset > 0) {
      sum = `calc(var(${baseVariable}) + ${rule.offset}px)`;
    }
    return rule.min === undefined ? sum : `max(${sum}, ${rule.min}px)`;
  }
  if ('factor' in rule) {
    return `calc(var(${baseVariable}) * ${formatNumber(rule.factor)})`;
  }
  return `calc(var(${baseVariable}) * var(${scaleVariable}))`;
}

function lineHeightExpression(rule: TextLineHeightRule, sizeVariable: string): string {
  if ('plus' in rule) {
    return rule.plus === 0 ? `var(${sizeVariable})` : `calc(var(${sizeVariable}) + ${rule.plus}px)`;
  }
  return `calc(var(${sizeVariable}) * ${formatNumber(rule.factor)})`;
}

function headingScaleVariableName(heading: number): string {
  return `--cl-heading-scale-h${heading + 1}`;
}

function roleDeclarations(
  roles: TextRoles,
  scaleVariable: (rule: TextSizeRule) => string,
): string[] {
  return Object.entries(roles).flatMap(([role, definition]) => {
    const sizeVariable = textSizeVariableName(role);
    const size = sizeExpression(
      definition.size,
      textBaseVariableName(definition.base),
      scaleVariable(definition.size),
    );
    return [
      `${sizeVariable}: ${size};`,
      `${textLineHeightVariableName(role)}: ${lineHeightExpression(definition.lineHeight, sizeVariable)};`,
    ];
  });
}

function isHeadingRole(definition: TextRole): boolean {
  return 'heading' in definition.size;
}

const GENERATED_HEADER = `/*
 * Generated by \`npm run generate:typography\` from \`src/theme/typography.ts\`.
 * Do not edit this file: add a role to the table, or change a rule there,
 * and generate again.
 */
`;

/**
 * The stylesheet of the table: the bases, the font families, the roles, the
 * heading scales, and one style utility per role.
 *
 * A custom property that refers to another is resolved where it is declared.
 * So that a base, or a heading scale, can be set on an element below the
 * root and still reach the roles, the roles are declared wherever a base or
 * a scale can be set: on the root, and on an element that carries
 * `data-cl-typography`. An override set on such an element wins, because an
 * inline style, or a more specific selector, beats these rules.
 */
export function renderTypographyCss(roles: TextRoles = TEXT_ROLES): string {
  const headingRoles = Object.fromEntries(
    Object.entries(roles).filter(([, definition]) => isHeadingRole(definition)),
  );
  const otherRoles = Object.fromEntries(
    Object.entries(roles).filter(([, definition]) => !isHeadingRole(definition)),
  );
  const scaleVariable = (rule: TextSizeRule): string =>
    headingScaleVariableName('heading' in rule ? rule.heading : 0);

  const bases = Object.entries(DEFAULT_TEXT_BASES)
    .map(([base, value]) => `  ${textBaseVariableName(base as TextBase)}: ${value}px;`)
    .join('\n');
  const families = (Object.keys(TEXT_FONT_FAMILIES) as TextFontFamily[])
    .map((family) => `  ${textFontFamilyVariableName(family)}: ${TEXT_FONT_FAMILIES[family]};`)
    .join('\n');
  const declarations = (list: string[]): string => list.map((line) => `  ${line}`).join('\n');

  const scales = Object.entries(HEADING_SCALES)
    .map(([name, multiples]) => {
      const scaleVariables = multiples
        .map(
          (multiple, index) => `  ${headingScaleVariableName(index)}: ${formatNumber(multiple)};`,
        )
        .join('\n');
      return `${name === 'normal' ? ':root,\n[data-cl-typography],\n' : ''}[data-cl-heading-scale='${name}'] {\n${scaleVariables}\n${declarations(roleDeclarations(headingRoles, scaleVariable))}\n}`;
    })
    .join('\n\n');

  const utilities = Object.keys(roles)
    .map((role) => {
      const name = toKebabCase(role);
      return `  --text-cl-${name}: var(${textSizeVariableName(role)});\n  --text-cl-${name}--line-height: var(${textLineHeightVariableName(role)});`;
    })
    .join('\n');

  return `${GENERATED_HEADER}:root,
[data-cl-typography] {
  /* The bases of the text sizes. A platform sets them from what its host offers. */
${bases}

  /* The font families. */
${families}

  /* The text roles: a size follows its base, and a line height follows the size. */
${declarations(roleDeclarations(otherRoles, scaleVariable))}
}

/* The Markdown headings follow a heading scale: six multiples of the content base.
   The scale in use is named by \`data-cl-heading-scale\` on the element that carries the roles. */
${scales}

/* One style utility per role, \`text-cl-<role>\`, each with its line height. The style
   framework's own text sizes follow the roles as well, so that every text follows its base. */
@theme inline {
  --font-sans: var(${textFontFamilyVariableName('ui')});
  --font-mono: var(${textFontFamilyVariableName('code')});
  /* The sizes follow the roles. The line heights stay the framework's ratios, which
     scale with the size, and are what these utilities had before the roles existed. */
  --text-xs: var(${textSizeVariableName('small')});
  --text-sm: var(${textSizeVariableName('normal')});
  --text-base: var(${textSizeVariableName('large')});
${utilities}
}
`;
}
