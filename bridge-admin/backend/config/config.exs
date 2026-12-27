import Config

config :bridge_admin, BridgeAdmin.Endpoint,
  adapter: Phoenix.Endpoint.Cowboy2Adapter,
  render_errors: [formats: [json: BridgeAdmin.Errors], layout: false],
  server: false

config :phoenix, :json_library, Jason
config :logger, level: :warning
config :bridge_admin, :test, config_env() == :test
