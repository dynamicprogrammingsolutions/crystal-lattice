# slow-plugin

A test fixture, not a plugin to use. Its wheel takes a fixed time to build
(`CRYSTAL_SLOW_PLUGIN_BUILD_SECONDS`, 45 by default), so that a service's
first start stays in its startup phase for that long.

It belongs to the service lifecycle tests in `application/python/tests`
(`service_harness.py`, `run_slow_start`).
