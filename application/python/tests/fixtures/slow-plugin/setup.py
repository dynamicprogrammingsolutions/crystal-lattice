"""Sleep while the wheel is built, so that installing this plugin takes time.

The service lifecycle tests install a workspace whose first start installs
this plugin: a server that stays in its startup phase longer than a plain
health wait. The seconds come from ``CRYSTAL_SLOW_PLUGIN_BUILD_SECONDS``
(45 by default), so no network or machine speed is involved.
"""

import os
import time

from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel as _bdist_wheel

SECONDS = float(os.environ.get("CRYSTAL_SLOW_PLUGIN_BUILD_SECONDS", "45"))


class bdist_wheel(_bdist_wheel):
    def run(self) -> None:
        time.sleep(SECONDS)
        super().run()


setup(cmdclass={"bdist_wheel": bdist_wheel})
