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

    for event <- ["http_request", "http_request_init"] do
      ref =
        push(owner_socket, event, %{
          "request_id" => UUID.uuid4(),
          "session_id" => session_id,
          "method" => "GET",
          "path" => "/sessions",
          "body" => nil,
          "headers" => %{
            "X-Crystal-Bridge-Access-Token" => "private-account",
            "x-crystal-bridge-token" => "private-pairing",
            "Authorization" => "Bearer application"
          }
        })

      assert_push(^event, %{headers: forwarded})
      assert forwarded == %{"Authorization" => "Bearer application"}
      if event == "http_request_init", do: assert_reply(ref, :ok, _)
    end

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

  test "required six-digit pairing binds resume to the verified account", context do
    Agent.update(Bridge.AccessPolicy, &%{&1 | pairing_mode: :required})
    server_id = UUID.uuid4()
    owner = %{"access_token" => sign_access_token(context, "account-a")}
    {:ok, server} = connect(Bridge.Socket, %{"type" => "server"})
    {:ok, _, server} = subscribe_and_join(server, "server:#{server_id}", owner)

    registration =
      push(server, "register", %{
        "server_id" => server_id,
        "display_name" => "Owner",
        "computer_name" => "test.local"
      })

    assert_reply(registration, :ok, %{status: "registered"})
    {:ok, app} = connect(Bridge.Socket, %{"type" => "app"})
    {:ok, _, app} = subscribe_and_join(app, "app:owner", owner)
    auto = push(app, "authorize_server", %{"server_id" => server_id})
    assert_reply(auto, :error, %{reason: "pairing_required"})
    request = push(app, "pair_request", %{"server_id" => server_id})
    assert_reply(request, :ok, %{status: "requested"})
    assert_push("pairing_requested", %{code: code})
    assert code =~ ~r/^\d{6}$/
    submit = push(app, "pair_submit", %{"server_id" => server_id, "code" => code})
    assert_reply(submit, :ok, %{pairing_token: token})
    saved = %{"server_id" => server_id, "pairing_token" => token}
    {:ok, other} = connect(Bridge.Socket, %{"type" => "app"})

    {:ok, _, other} =
      subscribe_and_join(other, "app:other", %{
        "access_token" => sign_access_token(context, "account-b")
      })

    wrong = push(other, "resume_session", saved)
    assert_reply(wrong, :error, %{reason: "account_mismatch"})
    resume = push(app, "resume_session", saved)
    assert_reply(resume, :ok, %{session_id: _})
  end

  test "Phoenix redacts login and relay parameters for both channel types" do
    params = %{
      "access_token" => "access-value",
      "server_token" => "server-value",
      "pairing_token" => "pairing-value",
      "code" => "123456",
      "headers" => %{"Authorization" => "Bearer private-value"},
      "body" => "request-value"
    }

    filtered = inspect(Phoenix.Logger.filter_values(params))
    refute filtered =~ "-value"
    refute filtered =~ "123456"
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
