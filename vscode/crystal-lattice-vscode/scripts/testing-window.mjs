// Opens VS Code with the extension from these sources, in a profile of its own,
// so that the installed copy of the extension and the user's profile are left
// alone. The profile lives under /tmp where it is possible: VS Code does not
// start when the path of its socket passes 104 characters.
//
//   npm run test-window
//
// With CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER set in the environment, the page is
// served by that server (`npm run dev:webview`), and a change to it appears in
// the window without a reload.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const packageRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const folderToOpen = path.resolve(packageRoot, '..', '..');

/** VS Code to open: the one named, the one on the path, or the one the tests downloaded. */
function executable() {
  if (process.env.VSCODE_EXECUTABLE) {
    return process.env.VSCODE_EXECUTABLE;
  }
  const command = process.platform === 'win32' ? 'code.cmd' : 'code';
  if (spawnSync(command, ['--version'], { stdio: 'ignore' }).status === 0) {
    return command;
  }
  const downloads = path.join(packageRoot, '.vscode-test');
  for (const download of existsSync(downloads) ? readdirSync(downloads) : []) {
    for (const candidate of [
      'Visual Studio Code.app/Contents/MacOS/Code',
      'Code - OSS.app/Contents/MacOS/Code',
      'VSCode-linux-x64/code',
    ]) {
      const found = path.join(downloads, download, candidate);
      if (existsSync(found)) {
        return found;
      }
    }
  }
  console.error('No VS Code found. Name it in VSCODE_EXECUTABLE.');
  process.exit(1);
}

const shortTemporary = existsSync('/tmp') ? '/tmp' : os.tmpdir();
const profile = path.join(shortTemporary, 'crystal-lattice-window');
const data = path.join(profile, 'data');
const extensions = path.join(profile, 'extensions');
for (const directory of [data, extensions]) {
  mkdirSync(directory, { recursive: true });
}

const child = spawn(
  executable(),
  [
    `--extensionDevelopmentPath=${packageRoot}`,
    `--user-data-dir=${data}`,
    `--extensions-dir=${extensions}`,
    '--new-window',
    '--disable-workspace-trust',
    '--skip-welcome',
    folderToOpen,
  ],
  { stdio: 'ignore', detached: true },
);
child.unref();
console.log(`The testing window is opening. Its profile is ${profile}.`);
console.log(
  process.env.CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER
    ? `The page is served by ${process.env.CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER}.`
    : 'The page is the built one: run `npm run build`, then reload the window, after a change.',
);
