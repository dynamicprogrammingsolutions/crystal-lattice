defmodule Bridge.HttpRouterTest do
  use ExUnit.Case, async: false
  import Plug.Conn
  import Plug.Test

  @opts Bridge.HttpRouter.init([])

  setup do
    :ets.delete_all_objects(:bridge_servers)
    :ets.delete_all_objects(:bridge_pairing_codes)
    :ets.delete_all_objects(:bridge_sessions)
    :ok
  end

  test "capabilities advertise opt-in HTTP transfer support" do
    conn =
      conn(:get, "/bridge/v1/capabilities")
      |> Bridge.HttpRouter.call(@opts)

    assert conn.status == 200

    assert Jason.decode!(conn.resp_body) == %{
             "protocol_version" => 1,
             "http_proxy" => true,
             "request_body_download" => true,
             "response_body_upload" => true,
             "modes" => ["http", "hybrid"],
             "authentication" => %{
               "version" => 1,
               "path" => "/bridge/v1/authentication"
             }
           }
  end

  test "a preflight admits the headers a request of the SDK carries, from any origin" do
    headers = [
      "content-type",
      "authorization",
      "x-crystal-bridge-access-token",
      "x-crystal-bridge-token",
      "x-crystal-bridge-body-present",
      "idempotency-key"
    ]

    conn =
      conn(:options, "/bridge/v1/proxy/sessions")
      |> put_req_header("origin", "https://app.example")
      |> put_req_header("access-control-request-method", "POST")
      |> put_req_header(
        "access-control-request-headers",
        Enum.join(headers, ", ")
      )
      |> Bridge.HttpRouter.call(@opts)

    assert conn.status == 204
    assert get_resp_header(conn, "access-control-allow-origin") == ["*"]
    assert get_resp_header(conn, "access-control-allow-methods") == ["GET, POST, PUT, PATCH, DELETE, OPTIONS"]

    [allowed] = get_resp_header(conn, "access-control-allow-headers")

    for header <- headers do
      assert header in String.split(allowed, ", ")
    end
  end

  # A page that creates a session through the bridge sends the SDK's
  # idempotency key: before the bridge admitted it, the browser stopped the
  # request at its preflight, and only reads went through.
  test "a preflight that asks for the idempotency key is answered with it" do
    conn =
      conn(:options, "/bridge/v1/proxy/sessions")
      |> put_req_header("origin", "http://localhost:5173")
      |> put_req_header("access-control-request-method", "POST")
      |> put_req_header("access-control-request-headers", "content-type, idempotency-key")
      |> Bridge.HttpRouter.call(@opts)

    assert conn.status == 204
    [allowed] = get_resp_header(conn, "access-control-allow-headers")
    assert "idempotency-key" in String.split(allowed, ", ")
  end

  test "authentication descriptor reports effective public policy" do
    conn =
      conn(:get, "/bridge/v1/authentication")
      |> Bridge.HttpRouter.call(@opts)

    assert conn.status == 200
    assert get_resp_header(conn, "cache-control") == ["no-store"]

    assert Jason.decode!(conn.resp_body) == %{
             "version" => 1,
             "authentication" => %{"mode" => "local_open"},
             "pairing" => %{"mode" => "required"}
           }
  end

  test "OIDC discovery filters active servers by account subject" do
    auth = setup_oidc_policy(:disabled)
    identity_a = identity(auth.policy, "account-a")
    identity_b = identity(auth.policy, "account-b")
    server_a = register_server(identity_a)
    server_b = register_server(identity_b)

    conn =
      conn(:get, "/bridge/v1/servers")
      |> put_req_header(
        "x-crystal-bridge-access-token",
        sign_access_token(auth.private_key, auth.policy, "account-a")
      )
      |> Bridge.HttpRouter.call(@opts)

    assert conn.status == 200
    server_ids = Jason.decode!(conn.resp_body)["servers"] |> Enum.map(& &1["server_id"])
    assert server_ids == [server_a.server_id]
    refute server_b.server_id in server_ids

    unauthenticated =
      conn(:get, "/bridge/v1/servers")
      |> Bridge.HttpRouter.call(@opts)

    assert unauthenticated.status == 401
    assert Jason.decode!(unauthenticated.resp_body)["error"] == "authentication_required"
  end

  test "pairing-disabled OIDC authorizes an owned server without a code" do
    auth = setup_oidc_policy(:disabled)
    owner = identity(auth.policy, "account-a")
    %{server_id: server_id} = register_server(owner)
    owner_token = sign_access_token(auth.private_key, auth.policy, "account-a")

    authorize_conn =
      json_conn(:post, "/bridge/v1/servers/authorize", %{
        server_id: server_id,
        client_id: "client-a"
      })
      |> put_req_header("x-crystal-bridge-access-token", owner_token)
      |> Bridge.HttpRouter.call(@opts)

    assert authorize_conn.status == 200
    pairing_token = Jason.decode!(authorize_conn.resp_body)["pairing_token"]
    assert is_binary(pairing_token)
    assert :ets.tab2list(:bridge_pairing_codes) == []

    resume_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: server_id})
      |> put_req_header("x-crystal-bridge-access-token", owner_token)
      |> put_req_header("x-crystal-bridge-token", pairing_token)
      |> Bridge.HttpRouter.call(@opts)

    assert resume_conn.status == 200

    other_account_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: server_id})
      |> put_req_header(
        "x-crystal-bridge-access-token",
        sign_access_token(auth.private_key, auth.policy, "account-b")
      )
      |> put_req_header("x-crystal-bridge-token", pairing_token)
      |> Bridge.HttpRouter.call(@opts)

    assert other_account_conn.status == 403
    assert Jason.decode!(other_account_conn.resp_body)["error"] == "account_mismatch"

    pairing_request =
      json_conn(:post, "/bridge/v1/pairings/request", %{
        server_id: server_id,
        client_id: "client-a"
      })
      |> put_req_header("x-crystal-bridge-access-token", owner_token)
      |> Bridge.HttpRouter.call(@opts)

    assert pairing_request.status == 409
    assert Jason.decode!(pairing_request.resp_body)["error"] == "pairing_disabled"
  end

  test "HTTP pairing issues a token and resume validates the server" do
    %{server_id: server_id, server_pid: server_pid} = register_server()
    client_id = UUID.uuid4()

    request_conn =
      json_conn(:post, "/bridge/v1/pairings/request", %{
        server_id: server_id,
        client_id: client_id
      })
      |> Bridge.HttpRouter.call(@opts)

    assert request_conn.status == 200
    request_body = Jason.decode!(request_conn.resp_body)
    assert is_binary(request_body["pairing_request_token"])
    assert_receive {:server_message, {:pairing_requested, ^client_id, code, _expires_at}}

    confirm_conn =
      json_conn(:post, "/bridge/v1/pairings/confirm", %{
        pairing_request_token: request_body["pairing_request_token"],
        code: code
      })
      |> Bridge.HttpRouter.call(@opts)

    assert confirm_conn.status == 200
    pairing_token = Jason.decode!(confirm_conn.resp_body)["pairing_token"]
    assert is_binary(pairing_token)

    resume_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: server_id})
      |> put_req_header("x-crystal-bridge-token", pairing_token)
      |> Bridge.HttpRouter.call(@opts)

    assert resume_conn.status == 200
    assert Jason.decode!(resume_conn.resp_body)["server_id"] == server_id

    stop_server(server_id, server_pid)
  end

  test "HTTP resume rejects server mismatch, invalid credentials, and unavailable servers" do
    %{server_id: server_id, server_pid: server_pid} = register_server()
    {:ok, pairing_token} = Bridge.PairingToken.issue(server_id, UUID.uuid4())

    mismatch_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: "wrong-server"})
      |> put_req_header("x-crystal-bridge-token", pairing_token)
      |> Bridge.HttpRouter.call(@opts)

    assert mismatch_conn.status == 409
    assert Jason.decode!(mismatch_conn.resp_body)["error"] == "server_mismatch"

    invalid_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: server_id})
      |> put_req_header("x-crystal-bridge-token", pairing_token <> "tampered")
      |> Bridge.HttpRouter.call(@opts)

    assert invalid_conn.status == 401
    assert Jason.decode!(invalid_conn.resp_body)["error"] == "invalid_pairing_token"

    stop_server(server_id, server_pid)

    unavailable_conn =
      json_conn(:post, "/bridge/v1/pairings/resume", %{server_id: server_id})
      |> put_req_header("x-crystal-bridge-token", pairing_token)
      |> Bridge.HttpRouter.call(@opts)

    assert unavailable_conn.status == 404
    assert Jason.decode!(unavailable_conn.resp_body)["error"] == "server_not_found"
  end

  test "HTTP proxy streams raw response bytes from the server upload" do
    original = System.get_env("BRIDGE_SHARED_ORIGIN")
    System.put_env("BRIDGE_SHARED_ORIGIN", "true")

    on_exit(fn ->
      if original,
        do: System.put_env("BRIDGE_SHARED_ORIGIN", original),
        else: System.delete_env("BRIDGE_SHARED_ORIGIN")
    end)

    %{server_id: server_id, server_pid: server_pid} = register_server()
    {:ok, pairing_token} = Bridge.PairingToken.issue(server_id, UUID.uuid4())

    frontend_task =
      Task.async(fn ->
        conn(:get, "/bridge/v1/proxy/binary?value=1")
        |> put_req_header("x-crystal-bridge-token", pairing_token)
        |> put_req_header("cookie", "session=synthetic")
        |> put_req_header("authorization", "Bearer application")
        |> Bridge.HttpRouter.call(@opts)
      end)

    assert_receive {:server_message, {:http_request_v2, request}}, 1_000
    refute Map.has_key?(request.headers, "cookie")
    assert request.headers["authorization"] == "Bearer application"
    assert request.path == "/binary?value=1"
    assert request.request_body_present == false
    refute Map.has_key?(request, :body)

    Phoenix.PubSub.broadcast(
      Bridge.PubSub,
      Bridge.HttpTransfer.topic(request.request_id),
      {:http_response_v2_init, server_id,
       %{
         "status" => 200,
         "headers" => %{
           "content-type" => "application/octet-stream",
           "content-length" => "999",
           "Set-Cookie" => "untrusted=1",
           "Location" => "/other",
           "X-Accel-Redirect" => "/internal"
         }
       }}
    )

    payload = <<0, 1, 2, 255, 10, 20>>

    upload_task =
      Task.async(fn ->
        conn(
          :put,
          request.response_body_path,
          payload
        )
        |> put_req_header(
          "authorization",
          "Bearer #{request.response_body_token}"
        )
        |> Bridge.HttpRouter.call(@opts)
      end)

    frontend_conn = Task.await(frontend_task, 2_000)
    upload_conn = Task.await(upload_task, 2_000)

    for header <- ~w(set-cookie location x-accel-redirect),
        do: assert(get_resp_header(frontend_conn, header) == [])

    assert get_resp_header(frontend_conn, "x-content-type-options") == ["nosniff"]
    assert frontend_conn.status == 200
    assert IO.iodata_to_binary(frontend_conn.resp_body) == payload
    assert get_resp_header(frontend_conn, "content-length") == []
    assert upload_conn.status == 204

    stop_server(server_id, server_pid)
  end

  test "HTTP proxy exposes request bodies to the server as raw bytes" do
    %{server_id: server_id, server_pid: server_pid} = register_server()
    {:ok, pairing_token} = Bridge.PairingToken.issue(server_id, UUID.uuid4())
    payload = <<255, 0, 42, 10, 99>>

    frontend_task =
      Task.async(fn ->
        conn(:post, "/bridge/v1/proxy/upload", payload)
        |> put_req_header("content-type", "application/octet-stream")
        |> put_req_header("content-length", Integer.to_string(byte_size(payload)))
        |> put_req_header("x-crystal-bridge-access-token", "account-token")
        |> put_req_header("x-crystal-bridge-token", pairing_token)
        |> Bridge.HttpRouter.call(@opts)
      end)

    assert_receive {:server_message, {:http_request_v2, request}}, 1_000
    assert request.request_body_present == true
    refute Map.has_key?(request.headers, "x-crystal-bridge-token")
    refute Map.has_key?(request.headers, "x-crystal-bridge-access-token")
    refute Map.has_key?(request.headers, "x-crystal-bridge-body-present")

    download_task =
      Task.async(fn ->
        conn(:get, request.request_body_path)
        |> put_req_header(
          "authorization",
          "Bearer #{request.request_body_token}"
        )
        |> Bridge.HttpRouter.call(@opts)
      end)

    download_conn = Task.await(download_task, 2_000)
    assert download_conn.status == 200
    assert IO.iodata_to_binary(download_conn.resp_body) == payload

    replay_conn =
      conn(:get, request.request_body_path)
      |> put_req_header(
        "authorization",
        "Bearer #{request.request_body_token}"
      )
      |> Bridge.HttpRouter.call(@opts)

    assert replay_conn.status == 401
    assert Jason.decode!(replay_conn.resp_body)["error"] == "already_consumed"

    Phoenix.PubSub.broadcast(
      Bridge.PubSub,
      Bridge.HttpTransfer.topic(request.request_id),
      {:http_response_v2_init, server_id,
       %{
         "status" => 201,
         "headers" => %{"content-type" => "application/json"}
       }}
    )

    upload_task =
      Task.async(fn ->
        conn(:put, request.response_body_path, ~s({"ok":true}))
        |> put_req_header(
          "authorization",
          "Bearer #{request.response_body_token}"
        )
        |> Bridge.HttpRouter.call(@opts)
      end)

    frontend_conn = Task.await(frontend_task, 2_000)
    upload_conn = Task.await(upload_task, 2_000)
    assert frontend_conn.status == 201
    assert IO.iodata_to_binary(frontend_conn.resp_body) == ~s({"ok":true})
    assert upload_conn.status == 204

    stop_server(server_id, server_pid)
  end

  test "transfer routes reject a credential for another request id" do
    %{server_id: server_id, server_pid: server_pid} = register_server()
    {:ok, pairing_token} = Bridge.PairingToken.issue(server_id, UUID.uuid4())

    frontend_task =
      Task.async(fn ->
        conn(:get, "/bridge/v1/proxy/request-id-check")
        |> put_req_header("x-crystal-bridge-token", pairing_token)
        |> Bridge.HttpRouter.call(@opts)
      end)

    assert_receive {:server_message, {:http_request_v2, request}}, 1_000

    mismatch_conn =
      conn(:get, "/bridge/v1/transfers/wrong-request/request-body")
      |> put_req_header(
        "authorization",
        "Bearer #{request.request_body_token}"
      )
      |> Bridge.HttpRouter.call(@opts)

    assert mismatch_conn.status == 401
    assert Jason.decode!(mismatch_conn.resp_body)["error"] == "invalid_transfer_token"

    Task.shutdown(frontend_task, :brutal_kill)
    stop_server(server_id, server_pid)
  end

  defp register_server(identity \\ nil) do
    test_pid = self()
    server_id = UUID.uuid4()

    server_pid =
      spawn(fn ->
        server_loop(test_pid)
      end)

    assert {:ok, _} =
             Bridge.ServerRegistry.register_server(server_id, %{
               display_name: "HTTP Test Server",
               computer_name: "test.local",
               location: nil,
               identity: identity,
               channel_pid: server_pid
             })

    on_exit(fn -> stop_server(server_id, server_pid) end)
    %{server_id: server_id, server_pid: server_pid}
  end

  defp server_loop(test_pid) do
    receive do
      :stop ->
        :ok

      message ->
        send(test_pid, {:server_message, message})
        server_loop(test_pid)
    end
  end

  defp stop_server(server_id, server_pid) do
    Bridge.ServerRegistry.unregister_server(server_id, server_pid)
    send(server_pid, :stop)
  end

  defp json_conn(method, path, body) do
    conn(method, path, Jason.encode!(body))
    |> put_req_header("content-type", "application/json")
  end

  defp setup_oidc_policy(pairing_mode) do
    previous_policy = Bridge.AccessPolicy.current()
    private_key = JOSE.JWK.generate_key({:rsa, 2048})
    {_, public_map} = private_key |> JOSE.JWK.to_public() |> JOSE.JWK.to_map()
    public_map = Map.put(public_map, "kid", "http-test-key")

    policy = %Bridge.AccessPolicy{
      mode: :oidc,
      pairing_mode: pairing_mode,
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

    %{policy: policy, private_key: private_key}
  end

  defp identity(policy, subject) do
    %Bridge.Identity{
      profile: :oidc,
      profile_id: policy.issuer <> "|" <> policy.client_id,
      issuer: policy.issuer,
      subject: subject,
      audience: policy.audience,
      expires_at: DateTime.add(DateTime.utc_now(), 600, :second),
      claims: %{}
    }
  end

  defp sign_access_token(private_key, policy, subject) do
    now = DateTime.utc_now() |> DateTime.to_unix()

    private_key
    |> JOSE.JWT.sign(
      %{"alg" => "RS256", "kid" => "http-test-key"},
      %{
        "iss" => policy.issuer,
        "aud" => policy.audience,
        "sub" => subject,
        "iat" => now,
        "exp" => now + 600
      }
    )
    |> JOSE.JWS.compact()
    |> elem(1)
  end
end
