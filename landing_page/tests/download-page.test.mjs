import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { load } from "js-yaml";

const pageUrl = new URL("../src/content/pages/download.yaml", import.meta.url);
const manageReleaseUrl = new URL(
  "../src/content/releases/manage.yaml",
  import.meta.url,
);
const cliReleaseUrl = new URL(
  "../src/content/releases/cli.yaml",
  import.meta.url,
);

const shellInstaller =
  "curl -fsSL https://download.crystallattice.dev/crystal-lattice-cli/install.sh | bash";
const powershellInstaller =
  "irm https://download.crystallattice.dev/crystal-lattice-cli/install.ps1 | iex";
const installationDocs = "$docsUrl/packages/application-python/installation/";
const manageDocs = "$docsUrl/packages/crystal-lattice-manage/#install";

async function loadPage() {
  const page = load(await readFile(pageUrl, "utf8"));
  assert.equal(page.sections.length, 1);
  return page.sections[0];
}

test("the download page offers the application as the primary install path of each system", async () => {
  const section = await loadPage();
  assert.equal(section.type, "downloads");
  assert.deepEqual(
    section.systems.map(({ id, files, alternative }) => ({
      id,
      primary: files[0].form,
      files: files.length,
      alternative: alternative?.form,
    })),
    [
      { id: "macos", primary: "app-with-cli", files: 1, alternative: "app" },
      {
        id: "windows-x64",
        primary: "app-with-cli",
        files: 1,
        alternative: "app",
      },
      {
        id: "windows-arm64",
        primary: "app-with-cli",
        files: 1,
        alternative: "app",
      },
      {
        id: "linux-x64",
        primary: "app-with-cli",
        files: 2,
        alternative: "app",
      },
      {
        id: "linux-arm64",
        primary: "app-with-cli",
        files: 2,
        alternative: "app",
      },
    ],
  );
  for (const system of section.systems) {
    for (const file of system.files) {
      assert.equal(file.form, "app-with-cli");
    }
    assert.equal(system.documentation.href, manageDocs);
  }
  for (const id of ["linux-x64", "linux-arm64"]) {
    const files = section.systems.find((system) => system.id === id).files;
    assert.equal(files[1].kind, "appimage");
  }
  assert.match(section.unsignedNote, /not signed/);
  assert.match(section.unsignedNote, /SmartScreen/);
});

test("the download page keeps the command-line tool alone in the approved three-method chooser", async () => {
  const section = await loadPage();
  const { methods } = section.cli;
  assert.equal(section.cli.defaultMethod, "macos-linux");
  assert.deepEqual(
    methods.map(({ tabLabel, kind }) => ({ tabLabel, kind })),
    [
      { tabLabel: "macOS/Linux", kind: "command" },
      { tabLabel: "Windows", kind: "command" },
      { tabLabel: "Manual", kind: "manual" },
    ],
  );
  assert.equal(methods[0].command, shellInstaller);
  assert.equal(methods[1].command, powershellInstaller);
  for (const method of methods) {
    assert.equal(method.documentation.href, installationDocs);
  }
  assert.equal(methods[2].download.href, "#cli-files");
  assert.equal(section.cliDocumentation.href, installationDocs);
});

test("no address of a released file is authored on the download page", async () => {
  const section = await loadPage();
  const { cli, ...rest } = section;
  assert.doesNotMatch(JSON.stringify(rest), /https:\/\/download\./);
  assert.doesNotMatch(JSON.stringify(cli.methods[2]), /https:\/\/download\./);
});

test("every file the download page names is released, with its address and digest", async () => {
  const section = await loadPage();
  const manage = load(await readFile(manageReleaseUrl, "utf8"));
  const cli = load(await readFile(cliReleaseUrl, "utf8"));
  assert.equal(manage.product, "Crystal Lattice Manage");
  assert.equal(cli.product, "Crystal Lattice CLI");
  assert.equal(manage.cliVersion, cli.version);

  const released = (release, target, form, kind) =>
    release.files.find(
      (file) =>
        file.target === target &&
        file.form === form &&
        (!kind || file.kind === kind),
    );
  for (const system of section.systems) {
    for (const ref of system.files) {
      const file = released(manage, ref.target, ref.form, ref.kind);
      assert.ok(
        file,
        `${system.id}: ${ref.target} ${ref.form} ${ref.kind ?? ""}`,
      );
      assert.equal(file.form, "app-with-cli");
    }
    assert.ok(
      released(manage, system.alternative.target, system.alternative.form),
      `${system.id}: the application alone`,
    );
  }
  for (const release of [manage, cli]) {
    for (const file of release.files) {
      assert.ok(file.url.endsWith(`/${file.name}`), file.name);
      assert.match(file.sha256, /^[0-9a-f]{64}$/);
      assert.ok(file.bytes > 0, file.name);
    }
  }
  assert.equal(cli.files.filter((file) => file.form === "archive").length, 6);
  assert.equal(cli.files.filter((file) => file.form === "installer").length, 2);
});
