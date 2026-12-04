defmodule Bridge.OIDCDiscoveryFixture do
  use Plug.Router

  plug(:match)
  plug(:dispatch)

  get "/issuer/.well-known/openid-configuration" do
    issuer = "http://127.0.0.1:#{conn.port}/issuer/"

    send_json(conn, %{
      issuer: issuer,
      jwks_uri: "http://127.0.0.1:#{conn.port}/jwks"
    })
  end

  get "/jwks" do
    send_json(conn, :persistent_term.get({__MODULE__, :jwks}))
  end

  match _ do
    Plug.Conn.send_resp(conn, 404, "")
  end

  defp send_json(conn, payload) do
    conn
    |> Plug.Conn.put_resp_content_type("application/json")
    |> Plug.Conn.send_resp(200, Jason.encode!(payload))
  end
end

defmodule Bridge.OIDCDiscoveryIntegrationTest do
  use ExUnit.Case, async: false

  test "verifier fetches real discovery and JWKS documents" do
    previous_policy = Bridge.AccessPolicy.current()
    private_key = JOSE.JWK.generate_key({:rsa, 2048})
    {_, public_map} = private_key |> JOSE.JWK.to_public() |> JOSE.JWK.to_map()
    public_map = Map.put(public_map, "kid", "fixture-key")
    :persistent_term.put({Bridge.OIDCDiscoveryFixture, :jwks}, %{"keys" => [public_map]})

    ref = {:bridge_oidc_fixture, make_ref()}
    {:ok, _pid} = Plug.Cowboy.http(Bridge.OIDCDiscoveryFixture, [], port: 0, ref: ref)
    port = :ranch.get_port(ref)
    issuer = "http://127.0.0.1:#{port}/issuer/"

    policy = %Bridge.AccessPolicy{
      mode: :oidc,
      pairing_mode: :disabled,
      issuer: issuer,
      client_id: "public-client",
      audience: "bridge-api",
      scopes: ["openid"],
      allowed_algorithms: ["RS256"],
      clock_skew_seconds: 30,
      access_token_ttl_seconds: 600
    }

    Agent.update(Bridge.AccessPolicy, fn _current -> policy end)
    :ok = Bridge.OIDCVerifier.reset_cache_for_test()

    on_exit(fn ->
      Plug.Cowboy.shutdown(ref)
      :persistent_term.erase({Bridge.OIDCDiscoveryFixture, :jwks})
      Agent.update(Bridge.AccessPolicy, fn _current -> previous_policy end)
      Bridge.OIDCVerifier.reset_cache_for_test()
    end)

    now = DateTime.utc_now() |> DateTime.to_unix()

    token =
      private_key
      |> JOSE.JWT.sign(
        %{"alg" => "RS256", "kid" => "fixture-key"},
        %{
          "iss" => issuer,
          "aud" => "bridge-api",
          "sub" => "account-1",
          "iat" => now,
          "exp" => now + 600
        }
      )
      |> JOSE.JWS.compact()
      |> elem(1)

    assert {:ok, identity} =
             Bridge.Identity.authenticate(%{"access_token" => token}, :frontend)

    assert identity.subject == "account-1"
    assert identity.issuer == issuer
  end
end
