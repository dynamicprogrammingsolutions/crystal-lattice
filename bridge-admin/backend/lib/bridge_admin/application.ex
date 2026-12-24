defmodule BridgeAdmin.Application do
  use Application

  def start(_, _) do
    children =
      if Application.fetch_env!(:bridge_admin, :test),
        do: [],
        else: [BridgeAdmin.Identity.worker()]

    Supervisor.start_link(children ++ [BridgeAdmin.Sessions, BridgeAdmin.Endpoint],
      strategy: :one_for_one,
      name: BridgeAdmin.Supervisor
    )
  end
end
