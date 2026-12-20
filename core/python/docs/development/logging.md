# Core Python logging

The Core SDK uses
[structlog](https://www.structlog.org/) for structured diagnostic output.
Applications can call `agent_core.utils.configure_logging` directly, while
Core loggers configure themselves on first use when the application has not
already done so.

## Two destinations

There are two destinations, each with its own level:

- the **console**, on the stream the application gives or on stdout, at
  `LOG_LEVEL`;
- the **application log**, when a log file is configured, at `LOG_FILE_LEVEL`
  (default `INFO`), rendered without color codes and rotated by size.

A record is written to each destination whose level it meets. The default
levels follow two jobs: the console is for the person who is watching, so it
shows warnings and errors; the application log is for diagnosis, so it holds
information as well, and everything the console shows. A console level below
the log's default lowers the log too, so that `LOG_LEVEL=DEBUG` gives debug
detail in both places; a `LOG_FILE_LEVEL` that is set explicitly is kept.

The application log is rotated: at 10 MB it is moved to `<name>.1`, up to
`<name>.5`, and a new log is started. `configure_logging` takes the size and
the number kept as `log_file_max_bytes` and `log_file_backup_count`.

An application that routes the records of standard-library loggers into the
same log calls `agent_core.utils.log_file_handler()` after configuring: the
handler writes the application log and rotates it. Its formatter is the
application's to set; a record that came from the structured log carries
`structured_rendered` and passes through a formatter unchanged.

## Enable and filter logs

Set environment variables before starting an application or test:

```bash
LOG_LEVEL=DEBUG pytest core/python/tests/test_core.py
LOG_LEVEL=DEBUG LOG_SCOPE=provider pytest core/python/tests/test_core.py
LOG_LEVEL=DEBUG LOG_DATA="chunk,partials" python your_app.py
LOG_LEVEL=DEBUG LOG_FILTER="messages[0].role:equals:system" python your_app.py
LOG_LEVEL=DEBUG LOG_POS=true python your_app.py
```

The first positional argument to `logger.debug`, `logger.info`, and related
structlog methods is already the `event` field. Do not also pass an `event=`
keyword:

```python
# Correct
logger.debug("message received", event_type="partial")

# Raises TypeError because event is supplied twice
logger.debug("message received", event="partial")
```

## Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `LOG_LEVEL` | Console level such as `DEBUG`, `INFO`, `WARNING`, or `ERROR` | `INFO` |
| `LOG_FILE_LEVEL` | Level of the application log | `INFO` when a log file is configured |
| `LOG_SCOPE` | Case-insensitive substring filter for the bound logger name | all scopes |
| `LOG_DATA` | Comma-separated whitelist of extra fields | all fields |
| `LOG_FILTER` | Comma-separated field conditions; every condition must match | no conditions |
| `LOG_POS` | Add a repository-relative `file:line` position when truthy | disabled |
| `LOG_COLORS` | Explicitly enable or disable ANSI colors | enabled |
| `LOG_FILE` | Write the application log to this file, in addition to the console | none |

`configure_logging(colors=..., log_file_path=..., log_file_level=...)` can
override color, file, and file-level settings. An explicit `log_file_path`
takes precedence over `LOG_FILE`, and `log_file_level` over `LOG_FILE_LEVEL`.

## Select output fields

`LOG_DATA` controls extra structured fields while retaining `event`,
`timestamp`, `level`, and `logger`:

```bash
# Variable absent: retain every field
LOG_LEVEL=DEBUG python your_app.py

# Empty value: retain only the standard fields
LOG_LEVEL=DEBUG LOG_DATA="" python your_app.py

# Retain selected extra fields
LOG_LEVEL=DEBUG LOG_DATA="chunk,partials" python your_app.py
```

Common fields include `chunk`, `partials`, `finals`, `core_partials`,
`messages`, `native_messages`, `final_native`, and `final_core`. A log call may
attach other fields; the whitelist is not a fixed event schema.

## Filter by field values

Each `LOG_FILTER` condition uses a field path followed by a condition:

| Condition | Meaning |
|---|---|
| `field:exists` | The resolved value is not `None` |
| `field:nonempty` | The value is a non-empty string, list, or dictionary |
| `field:equals:value` | The string representation equals `value` |
| `field:contains:text` | The string representation contains `text` |

Paths support dotted lookup and JSONPath-style array indices:

```bash
LOG_FILTER="chunk.reasoning:nonempty" LOG_LEVEL=DEBUG python your_app.py
LOG_FILTER="messages[0].role:equals:system" LOG_LEVEL=DEBUG python your_app.py
LOG_FILTER="chunk:exists,partials:nonempty" LOG_LEVEL=DEBUG python your_app.py
```

Comma-separated conditions use AND semantics.

## Logger scopes

Core commonly binds these logger names:

- `core` for request and session orchestration;
- `provider` for provider-wrapper processing;
- `extension` for provider-extension processing;
- `feature` for feature processing.

`LOG_SCOPE` performs a case-insensitive substring match, so applications and
plugins may use more specific bound names while retaining useful filtering.

## Source positions and files

Enable repository-relative source positions with:

```bash
LOG_POS=true LOG_LEVEL=DEBUG python your_app.py
```

Write the application log to a file with:

```bash
LOG_FILE=tmp/core-debug.log LOG_LEVEL=DEBUG python your_app.py
```

If Core cannot open the file, no application log is written; the console is
not affected.