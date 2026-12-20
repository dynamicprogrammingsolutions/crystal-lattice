/**
 * What in a message becomes a file reference on VS Code. Change it here.
 *
 * Three patterns, and one rule:
 *
 * 1. `PROSE_FILE_PATH`: a file path written in prose, with no link and no
 *    backticks, as in `See src/app/main.ts:42`. Each whole match is a
 *    reference. It needs the `g` flag. Code, and text that is a link
 *    already, are never searched.
 * 2. `FILE_NAME`: what a file name alone has to match. It is asked when a
 *    link target or a backticked value has no directory part, so that
 *    phrases such as `npm install` or `example.com` stay what they are.
 * 3. A link target or a backticked value that has a directory part is
 *    always a reference (`src/app/main.ts`, `./x.py`, `/abs/file.txt`).
 *
 * A web link is the target of a Markdown link that starts with `http:`,
 * `https:`, or `mailto:`; that is not decided here.
 */
export const PROSE_FILE_PATH =
  /(?<![\w$/\\.@:-])((?:[A-Za-z]:[\\/]|\/|~\/|\.{1,2}\/)?[\w.+-]*(?:[\\/][\w.+-]+)+\.[A-Za-z]{1,8}(?::\d{1,7}(?::\d{1,7})?|#L\d{1,7}(?:C\d{1,7})?)?)(?![\w/\\-])/g;

/** A file name by its extension. Add one here when an agent's file is not recognized. */
const EXTENSIONS = [
  'c',
  'cc',
  'cfg',
  'conf',
  'cpp',
  'cs',
  'css',
  'dart',
  'elm',
  'env',
  'ex',
  'exs',
  'fs',
  'gd',
  'go',
  'gradle',
  'h',
  'hpp',
  'htm',
  'html',
  'ini',
  'java',
  'js',
  'jsx',
  'json',
  'kt',
  'kts',
  'lock',
  'lua',
  'm',
  'mjs',
  'mm',
  'mts',
  'pl',
  'plist',
  'properties',
  'proto',
  'py',
  'r',
  'rb',
  'rs',
  'scss',
  'sh',
  'sql',
  'swift',
  'toml',
  'ts',
  'tsx',
  'txt',
  'xml',
  'yaml',
  'yml',
  'md',
  'markdown',
  'log',
  'svg',
  'png',
  'jpg',
  'jpeg',
  'gif',
  'pdf',
  'zip',
];

/** A file that is only its name: no extension to go by. */
const KNOWN_NAMES = [
  'Makefile',
  'Dockerfile',
  'Gnumakefile',
  'Jenkinsfile',
  'Justfile',
  'Gemfile',
  'Rakefile',
  'Procfile',
  'Brewfile',
  'LICENSE',
  'LICENCE',
  'Readme',
  'Changelog',
  'Authors',
  'Contributors',
  'Codeowners',
  'Owners',
  'Notice',
  'Build',
  'Workspace',
];

export const FILE_NAME = new RegExp(
  `^(?:[\\w.+-]+\\.(?:${EXTENSIONS.join('|')})|\\.[A-Za-z0-9_.-]{2,}|(?:${KNOWN_NAMES.join('|')}))$`,
  'i',
);
