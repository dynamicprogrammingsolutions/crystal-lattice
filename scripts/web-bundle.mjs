#!/usr/bin/env node
// The Web app bundle that the server ships, tracked inside the application
// package and refreshed from the Web shell's build.
//
//   node scripts/web-bundle.mjs          build the Web app and copy it into the package
//   node scripts/web-bundle.mjs --check  build it, and fail when the tracked copy differs
//
// `npm run web:bundle` and `npm run web:bundle:check` call this from the repository root.
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const buildDir = path.join(root, 'web', 'crystal-lattice-web', 'dist');
const targetDir = path.join(root, 'application', 'python', 'agent_terminal_app', 'web');
const check = process.argv.includes('--check');

if (!targetDir.endsWith(path.join('agent_terminal_app', 'web'))) {
  throw new Error(`Refusing to replace ${targetDir}: it is not the package's web folder.`);
}

function build() {
  // The build's list of files is noise here; its errors are not.
  const result = spawnSync('npm', ['run', 'web:build'], {
    cwd: root,
    stdio: ['ignore', 'ignore', 'inherit'],
    shell: process.platform === 'win32',
  });
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

/** The files of a directory, by relative name, with a hash of each content. */
function inventory(dir) {
  const files = new Map();
  const walk = (relative) => {
    for (const entry of readdirSync(path.join(dir, relative))) {
      const name = relative ? `${relative}/${entry}` : entry;
      if (statSync(path.join(dir, name)).isDirectory()) {
        walk(name);
      } else {
        files.set(name, createHash('sha256').update(readFileSync(path.join(dir, name))).digest('hex'));
      }
    }
  };
  walk('');
  return files;
}

build();
const built = inventory(buildDir);
if (!built.has('index.html')) {
  console.error('The build produced no start page.');
  process.exit(1);
}
let tracked = new Map();
try {
  tracked = inventory(targetDir);
} catch (error) {
  if (error.code !== 'ENOENT') throw error;
}

const names = [...new Set([...built.keys(), ...tracked.keys()])].sort();
const differences = names.filter((name) => built.get(name) !== tracked.get(name));
const relative = path.relative(root, targetDir);
const bytes = [...built.keys()].reduce(
  (total, name) => total + statSync(path.join(buildDir, name)).size,
  0,
);

if (check) {
  if (differences.length > 0) {
    console.error(`The Web app bundle in ${relative} differs from the build, in ${differences.length} file(s):`);
    for (const name of differences.slice(0, 20)) {
      const state = !tracked.has(name) ? 'missing' : built.has(name) ? 'changed' : 'stale';
      console.error(`  ${state.padEnd(8)} ${name}`);
    }
    if (differences.length > 20) console.error(`  … and ${differences.length - 20} more`);
    console.error('Run `npm run web:bundle` and commit what it changes.');
    process.exit(1);
  }
  console.log(`The Web app bundle in ${relative} is current: ${built.size} files.`);
} else {
  rmSync(targetDir, { recursive: true, force: true });
  for (const name of built.keys()) {
    const target = path.join(targetDir, name);
    mkdirSync(path.dirname(target), { recursive: true });
    copyFileSync(path.join(buildDir, name), target);
  }
  console.log(
    `${differences.length === 0 ? 'Unchanged' : 'Updated'} ${relative}: ${built.size} files, ${(bytes / 1024).toFixed(0)} KB.`,
  );
}
