import { execFile, spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { promisify } from 'node:util';
import { startBridgeAuthControl, startBridgeAuthFixture } from '../../../test/fixture/bridge-auth/backend';

jest.setTimeout(30 * 60_000);

test('saved server login through production macOS UI, Authentik and bridge', async () => {
  const executable = path.resolve(
    'build/bridge-auth-session/Build/Products/Release/Crystal Lattice Desktop.app/Contents/MacOS/Crystal Lattice Desktop',
  );
  const processes = await promisify(execFile)('ps', ['-ax', '-o', 'command=']);
  if (processes.stdout.split('\n').some(line => line.startsWith(executable))) {
    throw new Error('The isolated bridge-auth test app is already running. Close that test instance before rerunning.');
  }
  const fixture = await startBridgeAuthFixture();
  const control = await startBridgeAuthControl(fixture);
  const recordPath = path.resolve('build/bridge-auth-session-fixture.json');
  const prefix = 'com.dynamicprogrammingsolutions.crystallatticecontrol.bridgeauthtests';
  fs.mkdirSync(path.dirname(recordPath), { recursive: true });
  fs.writeFileSync(recordPath, JSON.stringify({
    ...fixture.record, directory: fixture.directory,
    controlUrl: control.url, controlKey: control.key,
    bundleIdentifier: `${prefix}.CrystalLatticeControlDesktopRN-macOS`,
  }), { mode: 0o600 });
  try {
    await new Promise<void>((resolve, reject) => {
      const child = spawn('xcodebuild', [
        '-workspace', 'macos/CrystalLatticeControlDesktopRN.xcworkspace',
        '-scheme', 'CrystalLatticeControlDesktopRN-macOS',
        '-configuration', 'Release', '-destination', 'platform=macOS,arch=arm64',
        '-derivedDataPath', path.resolve('build/bridge-auth-session'),
        `PRODUCT_BUNDLE_IDENTIFIER=${prefix}.$(TARGET_NAME:rfc1034identifier)`,
        'test', '-only-testing:CrystalLatticeControlDesktopRN-macOSUITests/BridgeAuthSessionUITests',
      ], { cwd: process.cwd(), env: { ...process.env, FORCE_BUNDLING: '1' }, stdio: 'inherit' });
      child.on('error', reject);
      child.on('exit', code => code === 0 ? resolve() : reject(new Error(`xcodebuild exited ${code}`)));
    });
    await fixture.verifyProxy();
  } finally {
    fs.rmSync(recordPath, { force: true });
    await control.close();
    await fixture.stop();
  }
});