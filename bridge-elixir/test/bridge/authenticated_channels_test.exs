defmodule Bridge.AuthenticatedChannelsTest do
  use ExUnit.Case, async: false
  import Phoenix.ChannelTest

  @endpoint Bridge.Endpoint

  setup do
    :ets.delete_all_objects(:bridge_servers)
    :ets.delete_all_objects(:bridge_pairing_codes)
    :ets.delete_all_objects(:bridge_sessions)

    previous_policy = Bridge.AccessPolicy.current()
    private_key = JOSE.JWK.generate_key({:rsa, 2048})
    {_, public_map} = private_key |> JOSE.JWK.to_public() |> JOSE.JWK.to_map()
    public_map = Map.put(public_map, "kid", "channel-test-key")

    policy = %Bridge.AccessPolicy{
      mode: :oidc,
      pairing_mode: :disabled,
      issuer: "https://auth.example/application/o/bridge/",
      client_id: "public-client",
      audience: "bridge-api",
      scopes: ["openid"],
      allowed_algorithms: ["RS256"],
      clock_skew_seconds: 30,
      access_token_ttl_seconds: 600
    }

    Agent.update(Bridge.AccessPolicy, fn _current -> policy end)

    :ok =
      Bridge.OIDCVerifier.install_documents_for_test(
        %{"issuer" => policy.issuer, "jwks_uri" => "https://unused.example/jwks"},
        %{"keys" => [public_map]}
      )

    on_exit(fn -> Agent.update(Bridge.AccessPolicy, fn _current -> previous_policy end) end)

    {:ok, private_key: private_key, policy: policy}
  end

  test "authenticated channels isolate discovery and authorize without a code", context do
    server_id = UUID.uuid4()
    owner_token = sign_access_token(context, "account-a")
    other_token = sign_access_token(context, "account-b")

    {:ok, server_socket} = connect(Bridge.Socket, %{"type" => "server"})

    {:ok, _reply, server_socket} =
      subscribe_and_join(
        server_socket,
        "server:#{server_id}",
        %{"access_token" => owner_token}
      )

    register_ref =
      push(server_socket, "register", %{
        "server_id" => server_id,
        "display_name" => "Authenticated Server",
        "computer_name" => "auth.local"
      })

    assert_reply(register_ref, :ok, %{status: "registered"})

    {:ok, owner_socket} = connect(Bridge.Socket, %{"type" => "app"})

    {:ok, _reply, owner_socket} =
      subscribe_and_join(
        owner_socket,
        "app:owner-client",
        %{"access_token" => owner_token}
      )

    list_ref = push(owner_socket, "list_servers", %{})
    assert_reply(list_ref, :ok, %{servers: [%{server_id: ^server_id}]})

    authorize_ref = push(owner_socket, "authorize_server", %{"server_id" => server_id})
    assert_reply(authorize_ref, :ok, %{session_id: session_id, pairing_token: pairing_token})
    assert is_binary(session_id)
    assert is_binary(pairing_token)
    assert :ets.tab2list(:bridge_pairing_codes) == []

    {:ok, other_socket} = connect(Bridge.Socket, %{"type" => "app"})

    {:ok, _reply, other_socket} =
      subscribe_and_join(
        other_socket,
        "app:other-client",
        %{"access_token" => other_token}
      )

    other_list_ref = push(other_socket, "list_servers", %{})
    assert_reply(other_list_ref, :ok, %{servers: []})

    other_authorize_ref =
      push(other_socket, "authorize_server", %{"server_id" => server_id})

    assert_reply(other_authorize_ref, :error, %{reason: "account_mismatch"})

    cross_account_request_ref =
      push(other_socket, "http_request", %{
        "request_id" => UUID.uuid4(),
        "session_id" => session_id,
        "method" => "GET",
        "path" => "/sessions",
        "headers" => %{},
        "body" => nil
      })

    assert_reply(cross_account_request_ref, :error, %{reason: "account_mismatch"})
  end

  test "OIDC channels reject missing account credentials" do
    {:ok, server_socket} = connect(Bridge.Socket, %{"type" => "server"})

    assert {:error, %{reason: "authentication_required"}} =
             subscribe_and_join(server_socket, "server:missing-token", %{})

    {:ok, app_socket} = connect(Bridge.Socket, %{"type" => "app"})

    assert {:error, %{reason: "authentication_required"}} =
             subscribe_and_join(app_socket, "app:missing-token", %{})
  end

  defp sign_access_token(context, subject) do
    now = DateTime.utc_now() |> DateTime.to_unix()

    context.private_key
    |> JOSE.JWT.sign(
      %{"alg" => "RS256", "kid" => "channel-test-key"},
      %{
        "iss" => context.policy.issuer,
        "aud" => context.policy.audience,
        "sub" => subject,
        "iat" => now,
        "exp" => now + 600
      }
    )
    |> JOSE.JWS.compact()
    |> elem(1)
  end
end
