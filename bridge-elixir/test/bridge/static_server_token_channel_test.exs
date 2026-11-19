defmodule Bridge.StaticServerTokenChannelTest do
  use ExUnit.Case, async: false
  import Phoenix.ChannelTest

  @endpoint Bridge.Endpoint

  setup do
    previous_policy = Bridge.AccessPolicy.current()

    policy = %Bridge.AccessPolicy{
      mode: :static_server_token,
      pairing_mode: :required,
      server_token: "static-server-secret",
      scopes: [],
      allowed_algorithms: [],
      clock_skew_seconds: 0,
      access_token_ttl_seconds: 600
    }

    Agent.update(Bridge.AccessPolicy, fn _current -> policy end)
    on_exit(fn -> Agent.update(Bridge.AccessPolicy, fn _current -> previous_policy end) end)
    :ok
  end

  test "server channel requires the configured static token" do
    {:ok, socket} = connect(Bridge.Socket, %{"type" => "server"})

    assert {:error, %{reason: "invalid_server_token"}} =
             subscribe_and_join(socket, "server:missing", %{})

    {:ok, socket} = connect(Bridge.Socket, %{"type" => "server"})

    assert {:error, %{reason: "invalid_server_token"}} =
             subscribe_and_join(
               socket,
               "server:wrong",
               %{"server_token" => "wrong"}
             )

    {:ok, socket} = connect(Bridge.Socket, %{"type" => "server"})

    assert {:ok, _reply, _socket} =
             subscribe_and_join(
               socket,
               "server:allowed",
               %{"server_token" => "static-server-secret"}
             )
  end

  test "frontend channel remains pairing-gated without a login token" do
    {:ok, socket} = connect(Bridge.Socket, %{"type" => "app"})
    assert {:ok, _reply, _socket} = subscribe_and_join(socket, "app:client", %{})
  end
end
