const { execFileSync } = require("node:child_process");
const { existsSync } = require("node:fs");
const path = require("node:path");

const appPath = path.resolve(
  __dirname,
  "../ios/build-device/Build/Products/Debug-iphoneos/CrystalLattice.app"
);

function selectDevice() {
  const devices = JSON.parse(
    execFileSync("xcrun", ["xcdevice", "list", "--timeout", "5"], {
      encoding: "utf8",
    })
  ).filter(
    (device) =>
      device.available &&
      !device.simulator &&
      device.platform === "com.apple.platform.iphoneos"
  );

  if (devices.length === 0) {
    throw new Error(
      "No available iPhone or iPad. Connect a device and try again."
    );
  }

  if (devices.length > 1) {
    const choices = devices.map(
      (device) => `  ${device.name} (${device.identifier})`
    );
    throw new Error(
      [
        "Multiple devices are available. Pass a device identifier after `--`.",
        ...choices,
      ].join("\n")
    );
  }

  return devices[0].identifier;
}

try {
  if (!existsSync(path.join(appPath, "Info.plist"))) {
    throw new Error(
      "Device build is missing. Run `npm run mobile:ios-device:build` from the repository root first."
    );
  }

  const [device] = process.argv.slice(2);
  execFileSync(
    "xcrun",
    [
      "devicectl",
      "device",
      "install",
      "app",
      "--device",
      device || selectDevice(),
      appPath,
    ],
    { stdio: "inherit" }
  );
} catch (error) {
  console.error(error.message);
  process.exitCode = error.status || 1;
}
