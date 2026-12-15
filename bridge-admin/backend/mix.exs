defmodule BridgeAdmin.MixProject do
  use Mix.Project

  def project do
    [
      app: :bridge_admin,
      version: "0.1.0",
      elixir: "~> 1.17",
      start_permanent: Mix.env() == :prod,
      deps: [
        {:phoenix, "~> 1.7.21"},
        {:plug_cowboy, "~> 2.8"},
        {:jason, "~> 1.4"},
        {:oidcc, "~> 3.9"},
        {:req, "~> 0.5.0"}
      ]
    ]
  end

  def application do
    [extra_applications: [:logger, :ssl], mod: {BridgeAdmin.Application, []}]
  end
end
