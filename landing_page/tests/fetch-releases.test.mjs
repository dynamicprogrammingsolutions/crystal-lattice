import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import http from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

// The website names what the download domain serves: its build fetches the
// three release documents before Astro runs, and nothing is committed for a
// release. The committed files are the fallback for a domain that does not
// answer (a developer's machine without a network); a strict build fails
// instead of showing an old release.

const script = new URL("../scripts/fetch-releases.mjs", import.meta.url);
const committed = {
  cli: 'product: "Crystal Lattice CLI"\nversion: "0.0.1-committed"\ntag: "t"\nfiles: []\n',
  manage:
    'product: "Crystal Lattice Manage"\nversion: "0.0.1-committed"\ntag: "t"\nfiles: []\n',
  desktop:
    'product: "Crystal Lattice Desktop"\nversion: "0.0.1-committed"\nbuildNumber: 1\nminimumMacos: "14.0"\narchitectures:\n  - "arm64"\ndmg:\n  filename: "a.dmg"\n  url: "https://x/a.dmg"\n  sha256: "0"\n',
};
const served = {
  "/crystal-lattice-cli/website-release.yaml":
    'product: "Crystal Lattice CLI"\nversion: "9.8.7"\ntag: "crystal-lattice-cli-v9.8.7"\nfiles:\n  - target: "linux-amd64"\n    form: "archive"\n    kind: "archive"\n    name: "a.tar.gz"\n    url: "https://download.example/crystal-lattice-cli/a.tar.gz"\n    bytes: 1\n    sha256: "abc"\n',
  "/crystal-lattice-manage/website-release.yaml":
    'product: "Crystal Lattice Manage"\nversion: "9.8.7"\ntag: "crystal-lattice-manage-v9.8.7"\nfiles: []\n',
  "/crystal-lattice-desktop/website-release.yaml":
    'product: "Crystal Lattice Desktop"\nversion: "9.8.7"\nbuildNumber: 7\nminimumMacos: "14.0"\narchitectures:\n  - "arm64"\n  - "x86_64"\ndmg:\n  filename: "Crystal-Lattice-Desktop-v9.8.7-universal.dmg"\n  url: "https://download.example/crystal-lattice-desktop/Crystal-Lattice-Desktop-v9.8.7-universal.dmg"\n  sha256: "b"\n',
};

function domain(answers) {
  const server = http.createServer((request, response) => {
    const body = answers[request.url];
    if (!body) {
      response.writeHead(404).end("not found");
      return;
    }
    response.writeHead(200, { "content-type": "text/yaml" }).end(body);
  });
  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => resolve(server));
  });
}

function site() {
  const root = mkdtempSync(path.join(tmpdir(), "crystal-site-"));
  const releases = path.join(root, "src", "content", "releases");
  mkdirSync(releases, { recursive: true });
  for (const [product, text] of Object.entries(committed)) {
    writeFileSync(path.join(releases, `${product}.yaml`), text);
  }
  return root;
}

// The child runs asynchronously: this process serves the domain it fetches
// from, and a synchronous child would block the server's event loop.
function fetchReleases(root, baseUrl, ...flags) {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [script.pathname, ...flags], {
      cwd: root,
      env: { ...process.env, CRYSTAL_LATTICE_RELEASES_BASE_URL: baseUrl },
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => (stdout += chunk));
    child.stderr.on("data", (chunk) => (stderr += chunk));
    child.on("close", (status) => resolve({ status, stdout, stderr }));
  });
}

test("the build takes the release documents from the domain", async () => {
  const server = await domain(served);
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${server.address().port}/`,
      "--strict",
    );
    assert.equal(result.status, 0, result.stderr);
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/cli.yaml"), "utf8"),
      served["/crystal-lattice-cli/website-release.yaml"],
    );
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/manage.yaml"), "utf8"),
      served["/crystal-lattice-manage/website-release.yaml"],
    );
    assert.equal(
      readFileSync(
        path.join(root, "src/content/releases/desktop.yaml"),
        "utf8",
      ),
      served["/crystal-lattice-desktop/website-release.yaml"],
    );
  } finally {
    server.close();
  }
});

test("the desktop document has its own shape, and another is refused", async () => {
  const server = await domain({
    ...served,
    "/crystal-lattice-desktop/website-release.yaml":
      served["/crystal-lattice-cli/website-release.yaml"],
  });
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${server.address().port}`,
      "--strict",
    );
    assert.equal(result.status, 1);
    assert.match(result.stderr, /not a release document of the expected shape/);
    assert.equal(
      readFileSync(
        path.join(root, "src/content/releases/desktop.yaml"),
        "utf8",
      ),
      committed.desktop,
    );
  } finally {
    server.close();
  }
});

test("a strict build fails on a document the domain lacks and keeps the file", async () => {
  const onlyTheTool = {
    [Object.keys(served)[0]]: Object.values(served)[0],
  };
  const server = await domain(onlyTheTool);
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${server.address().port}`,
      "--strict",
    );
    assert.equal(
      result.status,
      1,
      "the website must not show an old release silently",
    );
    assert.match(result.stderr, /HTTP 404/);
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/manage.yaml"), "utf8"),
      committed.manage,
      "the file that was not replaced is left as it was",
    );
    assert.equal(
      readFileSync(
        path.join(root, "src/content/releases/desktop.yaml"),
        "utf8",
      ),
      committed.desktop,
    );
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/cli.yaml"), "utf8"),
      served["/crystal-lattice-cli/website-release.yaml"],
    );
  } finally {
    server.close();
  }
});

test("a document of another shape is refused", async () => {
  const server = await domain({
    ...served,
    "/crystal-lattice-cli/website-release.yaml": "product: 1\n",
  });
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${server.address().port}`,
      "--strict",
    );
    assert.equal(result.status, 1);
    assert.match(result.stderr, /not a release document of the expected shape/);
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/cli.yaml"), "utf8"),
      committed.cli,
    );
  } finally {
    server.close();
  }
});

test("the tool's document may carry its build number, as a number", async () => {
  const withBuild =
    'product: "Crystal Lattice CLI"\nversion: "9.8.7+2"\nbuildNumber: 2\ntag: "crystal-lattice-cli-v9.8.7+2"\nfiles:\n  - target: "linux-amd64"\n    form: "archive"\n    kind: "archive"\n    name: "a.tar.gz"\n    url: "https://download.example/crystal-lattice-cli/a.tar.gz"\n    bytes: 1\n    sha256: "abc"\n';
  const accepted = await domain({
    ...served,
    "/crystal-lattice-cli/website-release.yaml": withBuild,
  });
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${accepted.address().port}`,
      "--strict",
    );
    assert.equal(result.status, 0, result.stderr);
    assert.equal(
      readFileSync(path.join(root, "src/content/releases/cli.yaml"), "utf8"),
      withBuild,
    );
  } finally {
    accepted.close();
  }
  // A build number that is not a number is another shape.
  const refused = await domain({
    ...served,
    "/crystal-lattice-cli/website-release.yaml": withBuild.replace(
      "buildNumber: 2",
      'buildNumber: "2"',
    ),
  });
  try {
    const root = site();
    const result = await fetchReleases(
      root,
      `http://127.0.0.1:${refused.address().port}`,
      "--strict",
    );
    assert.equal(result.status, 1);
    assert.match(result.stderr, /not a release document of the expected shape/);
  } finally {
    refused.close();
  }
});

test("without the strict flag a domain that does not answer leaves the committed files", async () => {
  const root = site();
  // Nothing listens at this loopback port.
  const result = await fetchReleases(root, "http://127.0.0.1:9");
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stderr + result.stdout, /the committed .* stays/);
  for (const [product, text] of Object.entries(committed)) {
    assert.equal(
      readFileSync(
        path.join(root, `src/content/releases/${product}.yaml`),
        "utf8",
      ),
      text,
    );
  }
});
