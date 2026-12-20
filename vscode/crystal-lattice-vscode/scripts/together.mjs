// Runs the npm scripts named on the command line together, until the first of
// them ends: then the others are stopped, and its exit code is the result.
//
//   node scripts/together.mjs dev:webview watch:extension
import { spawn } from 'node:child_process';

const scripts = process.argv.slice(2);
if (scripts.length < 2) {
  console.error('Name at least two scripts to run together.');
  process.exit(2);
}

const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm';
const children = scripts.map((script) => spawn(npm, ['run', script], { stdio: 'inherit' }));

const stop = () => {
  for (const child of children) {
    if (child.exitCode === null) {
      child.kill('SIGTERM');
    }
  }
};
process.on('SIGINT', stop);
process.on('SIGTERM', stop);

const first = await Promise.race(
  children.map(
    (child) =>
      new Promise((resolve) => {
        child.on('exit', (code) => resolve(code ?? 1));
      }),
  ),
);
stop();
process.exit(first);
