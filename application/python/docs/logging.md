# Logging

Crystal Lattice writes to two places, for two readers.

| | Console | Application log |
|---|---|---|
| Where | The terminal. For a service, the service log. | A file in the workspace, `.crystal/crystal.log` by default |
| For | The person who is watching | Finding out why something went wrong |
| Level by default | `WARNING` | `INFO` |
| Set with | `--log-level`, or `LOG_LEVEL` | `--log-file-level`, or `LOG_FILE_LEVEL` |
| Holds | Warnings and errors, and one line per plugin while plugins are prepared | Everything the console shows, and information and debug detail as well |

A record below the level of a destination is not written there. The
application log never contains color codes.

## Levels

```console
$ crystal-lattice --console
$ crystal-lattice --console --log-level INFO
$ crystal-lattice --console --log-level DEBUG
$ crystal-lattice --console --log-level DEBUG --log-file-level INFO
```

`--log-level` sets what the console shows. When it is lower than the
application log's default, it lowers the log too, so that asking for `DEBUG`
gives debug detail in both places. `--log-file-level` sets the log alone and
is kept whatever the console level is.

The same variables are available for scripts and for services' environments:
`LOG_LEVEL` and `LOG_FILE_LEVEL`, with the flags taking precedence.

## Where the log is

```console
$ crystal-lattice --console --log-file /tmp/crystal.log
$ crystal-lattice --console --no-log-file
```

The default is `.crystal/crystal.log` in the workspace: the directory the
server is started in. The log is rotated by size: at 10 MB it is moved to
`crystal.log.1`, up to `crystal.log.5`, and a new log is started.

A service's server writes the same application log in its workspace. In
addition, the service log holds the supervisor's lines and what the server
prints to the console; see [Running the server as a service](service.md).

## A service's log level

Each service has its own level, so that one workspace can log debug detail
while the others stay quiet:

```console
$ crystal-lattice service install --project-dir ~/Dev/iocharts --log-level DEBUG
$ crystal-lattice service set-log-level --name iocharts --level DEBUG
$ crystal-lattice service set-log-level --name iocharts --level default
```

The level is stored with the service and reaches the server the next time it
starts:

```console
$ crystal-lattice service restart --name iocharts
```

`crystal-lattice service status --name iocharts` shows it as `log level`.

## While plugins are prepared

The first start of a workspace installs its plugins. The console shows one
line per plugin:

```text
Preparing plugin: /Users/me/Dev/iocharts/plugins/tools (3 of 12)
```

The log has more: when each plugin starts and finishes, how long it took,
and, at `DEBUG`, every line that pip, git, and npm printed. When an
installation fails, the error says what the tool printed last.

The start and finish events are for the log. A program that prepares
plugins itself through the SDK keeps its standard output for its own output:
the SDK's own console setting is `INFO` on standard output, so a log call
may mark its event `log_only=True`, which brings it to the console only at
`DEBUG`. The plugin manager marks its events so, except failures, which are
for the person at the console too.

## Records that repeat

A failure that repeats is not logged in full every time. The first
occurrence is an error with its traceback; afterwards it is a warning that
says how many times it repeated, and the recovery is one line. This is what
a server sees while it cannot reach its bridge.

A warning about a plugin's authoring, such as a reserved context key that
the plugin overrides, is reported once at `WARNING` with what the author
needs, and at `DEBUG` afterwards. If you maintain the plugin, the first
occurrence is the one to read.
