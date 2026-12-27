import { existsSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join } from "node:path";

export default async function cleanup() {
  const path = process.env.WAITLIST_TEST_DIRECTORY;
  const owner = process.env.WAITLIST_TEST_OWNER;
  if (path && owner && dirname(path) === tmpdir() &&
      basename(path).startsWith("crystal-waitlist-tests-") &&
      existsSync(join(path, ".owner")) &&
      readFileSync(join(path, ".owner"), "utf8") === owner) {
    rmSync(path, { recursive: true, force: true });
  }
}