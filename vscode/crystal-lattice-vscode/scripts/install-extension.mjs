// Installs the packaged extension into VS Code, through its own command line.
//
//   npm run install:extension        (packages first, then installs)
//
// The VS Code to install into is the one named in VSCODE_EXECUTABLE, else
// the usual command line of VS Code, else the application at its usual place
// on macOS. The build under .vscode-test is never used: a testing window
// loads the extension from the sources, and installing there is pointless.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const packageRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const pkg = JSON.parse(readFileSync(path.join(packageRoot, 'package.json'), 'utf8'));
const vsix = path.join(packageRoot, 'release', `${pkg.name}-${pkg.version}.vsix`);
const MACOS_APP_CLI = '/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code';

function commandLine() {
  if (process.env.VSCODE_EXECUTABLE) {
    return process.env.VSCODE_EXECUTABLE;
  }
  if (process.platform === 'darwin' && existsSync(MACOS_APP_CLI)) {
    return MACOS_APP_CLI;
  }
  return process.platform === 'win32' ? 'code.cmd' : 'code';
}

if (!existsSync(vsix)) {
  console.error(`No ${path.relative(packageRoot, vsix)}. Run "npm run package" first.`);
  process.exit(1);
}

const cli = commandLine();
const result = spawnSync(cli, ['--install-extension', vsix, '--force'], {
  stdio: 'inherit',
});
if (result.error) {
  console.error(
    `Could not run the command line of VS Code ("${cli}"): ${result.error.message}. ` +
      'Name the executable in VSCODE_EXECUTABLE.',
  );
  process.exit(1);
}
if (result.status !== 0) {
  process.exit(result.status ?? 1);
}
console.log(
  `Installed ${pkg.name} ${pkg.version} into VS Code. ` +
    'Run "Developer: Reload Window" in a window that has the extension open.',
);
