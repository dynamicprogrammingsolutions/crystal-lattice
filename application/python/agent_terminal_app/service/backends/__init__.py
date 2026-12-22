"""OS service manager backends.

Each module here implements ``agent_terminal_app.service.backend.ServiceBackend``
and exposes ``create_backend()``:

- ``launchd`` (macOS LaunchAgents)
- ``systemd`` (Linux user units)
- ``task_scheduler`` (Windows scheduled tasks)
"""
