defmodule Bridge.Application do
  use Application

  @impl true
  def start(_type, _args) do
    children = [
      {Phoenix.PubSub, name: Bridge.PubSub},
      {Task.Supervisor, name: Bridge.HttpProxyTaskSupervisor},
      Bridge.HttpTransferSupervisor,
      {Cluster.Supervisor,
       [Application.get_env(:libcluster, :topologies), [name: Bridge.ClusterSupervisor]]},
      Bridge.AccessPolicy,
      Bridge.OIDCVerifier,
      Bridge.ServerRegistry,
      Bridge.PairingManager,
      Bridge.PersistentPairingManager,
      Bridge.SessionManager,
      Bridge.Endpoint
    ]

    opts = [strategy: :one_for_one, name: Bridge.Supervisor]
    Supervisor.start_link(children, opts)
  end
end
