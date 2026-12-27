"""An application plugin that does nothing; its build is what takes time."""


class SlowPlugin:
    name = "slow_plugin"
    version = "0.1.0"

    def get_config_schema(self) -> dict:
        return {}

    def get_ui_elements(self, state, config=None, context=None) -> list:
        return []
