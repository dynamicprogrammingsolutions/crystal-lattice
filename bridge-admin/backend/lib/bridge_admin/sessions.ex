defmodule BridgeAdmin.Sessions do
  @moduledoc "Short-lived, single-instance sessions. A restart signs operators out."
  use GenServer
  @limit 4096
  @login_ttl 300
  @session_ttl 3600
  def start_link(_), do: GenServer.start_link(__MODULE__, %{}, name: __MODULE__)
  def random, do: :crypto.strong_rand_bytes(32) |> Base.url_encode64(padding: false)

  def login(destination \\ nil) do
    item = %{destination: destination, state: random(), nonce: random(), verifier: random()}
    put(item, @login_ttl)
  end

  def issue(sub, pk), do: put(%{sub: sub, pk: pk, csrf: random()}, @session_ttl)
  defp put(data, ttl), do: GenServer.call(__MODULE__, {:put, data, ttl})
  def get(id), do: GenServer.call(__MODULE__, {:get, id, false})
  def take(id), do: GenServer.call(__MODULE__, {:get, id, true})
  defp now, do: System.monotonic_time(:second)
  @impl true
  def init(state) do
    :timer.send_interval(60_000, :cleanup)
    {:ok, state}
  end

  @impl true
  def handle_info(:cleanup, state) do
    time = now()
    {:noreply, Map.reject(state, fn {_, {until, _}} -> until <= time end)}
  end

  @impl true
  def handle_call({:put, _, _}, _, state) when map_size(state) >= @limit,
    do: {:reply, :full, state}

  def handle_call({:put, data, ttl}, _, state) do
    id = random()
    {:reply, {:ok, id, data}, Map.put(state, id, {now() + ttl, data})}
  end

  def handle_call({:get, id, take}, _, state) do
    time = now()

    case state[id] do
      {until, data} when until > time ->
        {:reply, data, if(take, do: Map.delete(state, id), else: state)}

      _ ->
        {:reply, nil, Map.delete(state, id)}
    end
  end
end
