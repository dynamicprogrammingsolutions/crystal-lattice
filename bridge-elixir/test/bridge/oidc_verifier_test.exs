defmodule Bridge.OIDCVerifierTest do
  use ExUnit.Case, async: true

  setup do
    private_key = JOSE.JWK.generate_key({:rsa, 2048})
    {_, public_map} = private_key |> JOSE.JWK.to_public() |> JOSE.JWK.to_map()
    public_map = Map.put(public_map, "kid", "test-key")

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

    {:ok, private_key: private_key, jwks: %{"keys" => [public_map]}, policy: policy}
  end

  test "verifies a signed token and returns normalized identity", context do
    now = 2_000_000_000

    token =
      sign(context.private_key, %{
        "iss" => context.policy.issuer,
        "aud" => context.policy.audience,
        "sub" => "account-1",
        "iat" => now - 10,
        "nbf" => now - 10,
        "exp" => now + 600
      })

    assert {:ok, identity} =
             Bridge.OIDCVerifier.verify_with_jwks(
               token,
               context.policy,
               context.jwks,
               now
             )

    assert identity.profile == :oidc
    assert identity.profile_id == context.policy.issuer <> "|" <> context.policy.client_id
    assert identity.issuer == context.policy.issuer
    assert identity.subject == "account-1"
    assert identity.audience == "bridge-api"
    assert DateTime.to_unix(identity.expires_at) == now + 600
  end

  test "accepts audience lists", context do
    now = 2_000_000_000

    token =
      sign(context.private_key, %{
        "iss" => context.policy.issuer,
        "aud" => ["another-api", context.policy.audience],
        "sub" => "account-1",
        "exp" => now + 60
      })

    assert {:ok, _identity} =
             Bridge.OIDCVerifier.verify_with_jwks(
               token,
               context.policy,
               context.jwks,
               now
             )
  end

  test "rejects wrong audience and expired tokens", context do
    now = 2_000_000_000

    wrong_audience =
      sign(context.private_key, %{
        "iss" => context.policy.issuer,
        "aud" => "wrong-api",
        "sub" => "account-1",
        "exp" => now + 60
      })

    expired =
      sign(context.private_key, %{
        "iss" => context.policy.issuer,
        "aud" => context.policy.audience,
        "sub" => "account-1",
        "exp" => now - 31
      })

    assert {:error, :invalid_claims} =
             Bridge.OIDCVerifier.verify_with_jwks(
               wrong_audience,
               context.policy,
               context.jwks,
               now
             )

    assert {:error, :invalid_claims} =
             Bridge.OIDCVerifier.verify_with_jwks(
               expired,
               context.policy,
               context.jwks,
               now
             )
  end

  test "rejects unknown signing keys and unsupported algorithms", context do
    now = 2_000_000_000

    token =
      sign(
        context.private_key,
        %{
          "iss" => context.policy.issuer,
          "aud" => context.policy.audience,
          "sub" => "account-1",
          "exp" => now + 60
        },
        "other-key"
      )

    assert {:error, :unknown_signing_key} =
             Bridge.OIDCVerifier.verify_with_jwks(
               token,
               context.policy,
               context.jwks,
               now
             )

    unsupported_policy = %{context.policy | allowed_algorithms: ["ES256"]}

    assert {:error, :unsupported_algorithm} =
             Bridge.OIDCVerifier.verify_with_jwks(
               sign(context.private_key, %{
                 "iss" => context.policy.issuer,
                 "aud" => context.policy.audience,
                 "sub" => "account-1",
                 "exp" => now + 60
               }),
               unsupported_policy,
               context.jwks,
               now
             )
  end

  defp sign(private_key, claims, kid \\ "test-key") do
    private_key
    |> JOSE.JWT.sign(%{"alg" => "RS256", "kid" => kid}, claims)
    |> JOSE.JWS.compact()
    |> elem(1)
  end
end
