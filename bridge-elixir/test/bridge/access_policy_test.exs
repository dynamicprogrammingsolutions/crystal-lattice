defmodule Bridge.AccessPolicyTest do
  use ExUnit.Case, async: true

  test "defaults to explicit local-open with required pairing" do
    assert {:ok, policy} = Bridge.AccessPolicy.load(%{})
    assert policy.mode == :local_open
    assert policy.pairing_mode == :required

    assert Bridge.AccessPolicy.descriptor(policy) == %{
             version: 1,
             authentication: %{mode: "local_open"},
             pairing: %{mode: "required"}
           }
  end

  test "builds the public OIDC descriptor without secret fields" do
    assert {:ok, policy} =
             Bridge.AccessPolicy.load(%{
               "BRIDGE_AUTH_MODE" => "oidc",
               "BRIDGE_PAIRING_MODE" => "disabled",
               "BRIDGE_OIDC_ISSUER" => "https://auth.example/application/o/bridge/",
               "BRIDGE_OIDC_CLIENT_ID" => "public-client",
               "BRIDGE_OIDC_AUDIENCE" => "bridge-api",
               "BRIDGE_OIDC_SCOPES" => "openid profile custom",
               "BRIDGE_OIDC_ALLOWED_ALGORITHMS" => "RS256, ES256",
               "BRIDGE_OIDC_CLOCK_SKEW_SECONDS" => "15",
               "BRIDGE_OIDC_ACCESS_TOKEN_TTL_SECONDS" => "600"
             })

    assert policy.allowed_algorithms == ["RS256", "ES256"]
    assert policy.clock_skew_seconds == 15

    assert Bridge.AccessPolicy.descriptor(policy) == %{
             version: 1,
             authentication: %{
               mode: "oidc",
               provider: "oidc",
               issuer: "https://auth.example/application/o/bridge/",
               client_id: "public-client",
               audience: "bridge-api",
               scopes: ["openid", "profile", "custom"],
               flows: %{
                 authorization_code_pkce: true,
                 device_authorization: true
               }
             },
             pairing: %{mode: "disabled"}
           }
  end

  test "rejects pairing disabled without OIDC" do
    assert {:error, {"BRIDGE_PAIRING_MODE", reason}} =
             Bridge.AccessPolicy.load(%{
               "BRIDGE_AUTH_MODE" => "local_open",
               "BRIDGE_PAIRING_MODE" => "disabled"
             })

    assert reason =~ "only when BRIDGE_AUTH_MODE=oidc"
  end

  test "requires a static server token for static mode" do
    assert {:error, {"BRIDGE_SERVER_TOKEN", "is required"}} =
             Bridge.AccessPolicy.load(%{
               "BRIDGE_AUTH_MODE" => "static_server_token"
             })
  end

  test "rejects symmetric OIDC algorithms" do
    assert {:error, {"BRIDGE_OIDC_ALLOWED_ALGORITHMS", reason}} =
             Bridge.AccessPolicy.load(%{
               "BRIDGE_AUTH_MODE" => "oidc",
               "BRIDGE_OIDC_ISSUER" => "https://auth.example/",
               "BRIDGE_OIDC_CLIENT_ID" => "public-client",
               "BRIDGE_OIDC_AUDIENCE" => "bridge-api",
               "BRIDGE_OIDC_ALLOWED_ALGORITHMS" => "HS256"
             })

    assert reason =~ "asymmetric"
  end
end
