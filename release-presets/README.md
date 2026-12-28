# Release presets

A release preset says where each target of a product's release is built. A
build of a commit follows the preset; the release of that commit does not
build, so it never needs one.

A preset is a JSON file in this directory, under the product's name. The file's
stem is the preset's name, and `default.json` is the one a build uses when no
preset is named.

```json
{
  "description": "One sentence, for whoever chooses a preset.",
  "parallel": true,
  "targets": {
    "darwin-arm64": { "where": "local" },
    "darwin-amd64": { "where": "local", "via": "rosetta" },
    "windows-arm64": { "where": "machine" },
    "linux-amd64": { "where": "github" }
  }
}
```

Every product reads the same format, with `scripts/release_presets.py`. A preset
names each of the product's targets exactly once. One that leaves a target out,
names one twice, names a target the product does not have, or names an
environment that does not exist is refused, with the file and the target in the
message.

## Environments

| `where`     | Meaning                                                                                                     |
| ----------- | ----------------------------------------------------------------------------------------------------------- |
| `github`    | A GitHub runner, in the product's build workflow.                                                           |
| `local`     | The machine the release is driven from. `via` may be `rosetta` for an Intel target on an Apple Silicon Mac. |
| `container` | A Linux container on that machine, built from the product's own Dockerfile.                                 |
| `machine`   | Another computer over SSH.                                                                                  |

A preset never holds an address or an account. A product's build names its
machines through its own environment variables or options.

Which environments a product can build in is the product's to say. The
command-line tool's command (`release_cli.py`) and Crystal Lattice Manage's
(`build.py`) build in all four.

**A product that builds in `container`** brings a Dockerfile next to its
build command, and calls `scripts/build_container.py`, as both products do
for their machines with `scripts/build_machine.py`. The image is named
`<image>:<arch>`, is built when it is missing or older than its Dockerfile,
and holds only what the command needs to run: what runs inside is the
product's own build command with the commit's tree copied to it. The tool's
is `application/python/scripts/linux.Dockerfile` (its way:
`release_cli.py build_in_container`); the application's is
`desktop/crystal-lattice-manage/scripts/linux.Dockerfile`.

## Together or one after another

`parallel` (optional; `false` when absent) says whether a build runs the
environments that share nothing — GitHub, each machine, each container — at
the same time as the local targets and as each other. GitHub's run is
started first, since it takes the longest, and followed last. The local
targets always build one after another: they share the checkout, the caches
and the compiler's working directories. What an environment builds goes to
the store when that environment is done; a failure in one environment does
not stop the others, and the failures are reported together, each with the
tail of its output (`-- --sequential` builds one environment at a time
whatever the preset says). Both products' default presets build together.

For the tool that turns a build of every target from about half an hour into
about fifteen minutes; for the application, whose signed Mac bundle takes
longest, from about an hour and a half into about three quarters of that.

## Products

| Product                                   | Directory | Presets                                                                                                                                                                                                                                   |
| ----------------------------------------- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Crystal Lattice Manage                    | `manage/` | `default`: the Mac bundle on the maintainer's Mac, Windows ARM64 on its machine, Linux ARM64 in the Linux container there, the two x64 targets on GitHub.                                                                                 |
| The command-line tool (`crystal-lattice`) | `cli/`    | `default`: the Mac targets on the maintainer's Mac, Windows ARM64 on its machine, the other three on GitHub. `container`: the same, with both Linux targets in the Linux container on that Mac. `github`: everything on GitHub's runners. |

## Checking a preset

```
python scripts/release_presets.py cli --targets darwin-arm64 darwin-amd64 linux-amd64 linux-arm64 windows-amd64 windows-arm64
```

It prints the default preset, or names what is wrong with it.
