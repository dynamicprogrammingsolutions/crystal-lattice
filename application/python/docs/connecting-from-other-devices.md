# Connect from other devices

A workspace's server runs on your computer. Crystal Lattice Control Desktop
reaches it there; a phone reaches it when the server listens on your network,
or from anywhere through a bridge.

| Client | Where it works | What the server needs |
|---|---|---|
| Crystal Lattice Control Desktop | On this computer | Nothing more |
| A phone on the same network, by address | Your network | The server listens on the network |
| A phone on the same network, by automatic discovery (experimental) | Your network | The server listens on the network and advertises itself |
| A phone anywhere, through a bridge | Anywhere | The server registers with a bridge |

Crystal Lattice Manage shows the ways for each workspace under **Connect…**
and turns each one on with one button. The same is possible from the
command line, which is what this page describes.

## On this computer

Every server answers on `http://127.0.0.1:<port>`. This address is for
Crystal Lattice Control Desktop on the same computer; a phone cannot use it.

## On this network, by address

Let other devices reach the server:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --host 0.0.0.0
$ crystal-lattice service reinstall --name iocharts --network
```

`status` then reports the address for this network:

```console
$ crystal-lattice service status --name iocharts
```

```text
address: http://127.0.0.1:8123 (this computer); http://192.168.1.20:8123 (this network)
```

It is the address the server prints when it starts, the one your computer
prefers on its network. In Crystal Lattice Control, choose **New connection**
and enter it. If the computer is not on a network, the line ends after "this
computer".

`--local-only` takes the network off again.

## On this network, by automatic discovery (experimental)

Advertise the server, so that a phone on the network finds it without an
address:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --enable-bonjour
$ crystal-lattice service reinstall --name iocharts --advertise
```

In Crystal Lattice Control, choose **New connection → Automatic discovery**,
then the workspace. Automatic discovery depends on the network and on the
system's discovery service; it is marked experimental because it does not
work on every network.

Advertising needs the network, so `--advertise` turns it on too, and
`--local-only` refuses while advertising is on. `--no-advertise` turns it off.

## From anywhere, through a bridge

A bridge forwards requests between a phone and your computer, so the two
need no network in common. The bridge address is one value of your user
configuration and serves every workspace:

```console
$ crystal-lattice bridge check --url bridgedemo.crystallattice.dev
$ crystal-lattice config set application.bridge_url bridgedemo.crystallattice.dev
```

`bridge check` accepts a bare host and says whether a bridge answers and how
it signs people in; `--default` stands for the project's demonstration
bridge, `bridgedemo.crystallattice.dev`. Nothing is set until `config set`.
See [Application configuration](configuration.md#change-one-value-from-the-command-line)
for `config`.

Sign this computer in to the bridge:

```console
$ crystal-lattice auth login bridge
```

It opens a page in your browser where you approve this computer. The sign-in
is kept where every workspace on your user configuration finds it. The
demonstration bridge is invitation-based: the sign-in fails until your
account is invited.

Then let a workspace register with the bridge:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --enable-bridge
$ crystal-lattice service reinstall --name iocharts --use-bridge
```

`status` reports the bridge address and the state of the connection:

| `bridge` | Meaning |
|---|---|
| `off` | The workspace does not use a bridge. |
| `enabled, but no bridge address was found` | `--enable-bridge` without an address anywhere; set `application.bridge_url`. |
| `wss://…, connecting` | The server is registering. |
| `wss://…, connected` | Registered; a phone can pick the workspace at the bridge. |
| `wss://…, sign_in_required` | Run `crystal-lattice auth login bridge`. In the workspace's folder, when only this workspace asks: it keeps a sign-in of its own. |
| `wss://…, disconnected` or `wss://…, error` | The server keeps trying; the service log says why. |

In Crystal Lattice Control, choose **New connection → Bridge Service**, enter
the bridge's address, sign in with your account, and pick the workspace.

After the bridge address changes, workspaces keep the previous one until
their servers restart:

```console
$ crystal-lattice service restart --name iocharts
```

`--no-bridge` stops a workspace from registering with a bridge.

## Names

Automatic discovery and the bridge each show a name for the workspace. By
default both are the workspace profile's name, which comes from its folder
(`iocharts`). To choose one:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --bonjour-service-name "Charts on the network" --bridge-display-name "Charts at the bridge"
$ crystal-lattice service reinstall --name iocharts --bridge-display-name "Charts at the bridge"
```

Each option names only its own service: a name at the bridge does not change
the name in automatic discovery. An empty value returns to the workspace's
own name:

```console
$ crystal-lattice service reinstall --name iocharts --bridge-display-name ""
```

## Changing an installed workspace

`service reinstall` changes what its options name and keeps everything else
the definition holds: the folder, the environment, the log level, and any
option not named. The server restarts; a workspace that was stopped stays
stopped. In text, `status` says what the server offers; in JSON, the
`address`, `discovery`, and `bridge` objects hold it.

| To | Run |
|---|---|
| Let other devices reach it | `service reinstall --name <name> --network` |
| Stop that | `service reinstall --name <name> --local-only` |
| Advertise it (experimental) | `service reinstall --name <name> --advertise` |
| Stop that | `service reinstall --name <name> --no-advertise` |
| Use the bridge | `service reinstall --name <name> --use-bridge` |
| Stop that | `service reinstall --name <name> --no-bridge` |
| Change the port | `service reinstall --name <name> --port <port>` |
| Install the service again as it is | `service reinstall --name <name>` |

## A port in use

When no server of a service runs and something else listens on its port,
`status` says so:

```text
state: stopped
detail: no process is running; port 8123 is in use by another program
port in use: True
```

Stop the other program, or give the service another port with
`service reinstall --name <name> --port <port>`.

## See also

- [Running the server as a service](service.md)
- [Application configuration](configuration.md#bridge-runtime-settings)
- [Logging](logging.md)
