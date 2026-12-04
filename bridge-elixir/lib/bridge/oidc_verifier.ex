defmodule Bridge.OIDCVerifier do
  @moduledoc false

  use GenServer

  @cache_ttl_seconds 300
  @max_document_bytes 1_000_000
  @http_timeout_ms 5_000

  def start_link(_opts) do
    GenServer.start_link(__MODULE__, %{}, name: __MODULE__)
  end

  @spec verify(String.t()) :: {:ok, Bridge.Identity.t()} | {:error, atom()}
  def verify(token) when is_binary(token) do
    GenServer.call(__MODULE__, {:verify, token}, @http_timeout_ms * 3)
  end

  @doc false
  def install_documents_for_test(discovery, jwks)
      when is_map(discovery) and is_map(jwks) do
    GenServer.call(__MODULE__, {:install_documents_for_test, discovery, jwks})
  end

  @doc false
  def reset_cache_for_test do
    GenServer.call(__MODULE__, :reset_cache_for_test)
  end

  @spec verify_with_jwks(String.t(), Bridge.AccessPolicy.t(), map(), integer()) ::
          {:ok, Bridge.Identity.t()} | {:error, atom()}
  def verify_with_jwks(token, policy, jwks, now_unix \\ DateTime.utc_now() |> DateTime.to_unix())

  def verify_with_jwks(
        token,
        %Bridge.AccessPolicy{mode: :oidc} = policy,
        %{"keys" => keys},
        now_unix
      )
      when is_binary(token) and is_list(keys) and is_integer(now_unix) do
    with {:ok, header} <- protected_header(token),
         :ok <- validate_header(header, policy.allowed_algorithms),
         {:ok, key_map} <- select_key(keys, header["kid"]),
         {:ok, claims} <- verify_signature(token, key_map, policy.allowed_algorithms),
         :ok <- validate_claims(claims, policy, now_unix) do
      {:ok,
       %Bridge.Identity{
         profile: :oidc,
         profile_id: profile_id(policy),
         issuer: claims["iss"],
         subject: claims["sub"],
         audience: policy.audience,
         expires_at: DateTime.from_unix!(claims["exp"]),
         claims: claims
       }}
    end
  end

  def verify_with_jwks(_token, _policy, _jwks, _now_unix), do: {:error, :invalid_token}

  @impl true
  def init(_state) do
    {:ok, %{discovery: nil, jwks: nil, fetched_at: nil}}
  end

  @impl true
  def handle_call({:verify, token}, _from, state) do
    policy = Bridge.AccessPolicy.current()

    case ensure_documents(policy, state, false) do
      {:ok, documents, state} ->
        case verify_with_jwks(token, policy, documents.jwks) do
          {:error, :unknown_signing_key} ->
            case ensure_documents(policy, state, true) do
              {:ok, refreshed, state} ->
                {:reply, verify_with_jwks(token, policy, refreshed.jwks), state}

              {:error, reason, state} ->
                {:reply, {:error, reason}, state}
            end

          result ->
            {:reply, result, state}
        end

      {:error, reason, state} ->
        {:reply, {:error, reason}, state}
    end
  end

  @impl true
  def handle_call({:install_documents_for_test, discovery, jwks}, _from, _state) do
    state = %{
      discovery: discovery,
      jwks: jwks,
      fetched_at: System.monotonic_time(:second)
    }

    {:reply, :ok, state}
  end

  @impl true
  def handle_call(:reset_cache_for_test, _from, _state) do
    {:reply, :ok, %{discovery: nil, jwks: nil, fetched_at: nil}}
  end

  defp ensure_documents(%Bridge.AccessPolicy{mode: :oidc} = policy, state, force) do
    if not force and cache_fresh?(state) do
      {:ok, state, state}
    else
      with {:ok, discovery} <- fetch_discovery(policy),
           {:ok, jwks} <- fetch_json(discovery["jwks_uri"]) do
        next_state = %{
          discovery: discovery,
          jwks: jwks,
          fetched_at: System.monotonic_time(:second)
        }

        {:ok, next_state, next_state}
      else
        {:error, reason} -> {:error, reason, state}
      end
    end
  end

  defp ensure_documents(_policy, state, _force) do
    {:error, :oidc_not_configured, state}
  end

  defp cache_fresh?(%{discovery: discovery, jwks: jwks, fetched_at: fetched_at})
       when is_map(discovery) and is_map(jwks) and is_integer(fetched_at) do
    System.monotonic_time(:second) - fetched_at < @cache_ttl_seconds
  end

  defp cache_fresh?(_state), do: false

  defp fetch_discovery(policy) do
    url =
      String.trim_trailing(policy.issuer, "/") <>
        "/.well-known/openid-configuration"

    with {:ok, discovery} <- fetch_json(url),
         true <- discovery["issuer"] == policy.issuer,
         jwks_uri when is_binary(jwks_uri) and jwks_uri != "" <- discovery["jwks_uri"] do
      {:ok, discovery}
    else
      false -> {:error, :issuer_mismatch}
      _ -> {:error, :invalid_discovery}
    end
  end

  defp fetch_json(url) when is_binary(url) do
    with {:ok, parsed} <- URI.new(url),
         :ok <- validate_fetch_uri(parsed),
         {:ok, body} <- http_get(url),
         true <- byte_size(body) <= @max_document_bytes,
         {:ok, document} <- Jason.decode(body),
         true <- is_map(document) do
      {:ok, document}
    else
      false -> {:error, :document_too_large}
      {:error, reason} when is_atom(reason) -> {:error, reason}
      _ -> {:error, :invalid_provider_document}
    end
  end

  defp fetch_json(_url), do: {:error, :invalid_provider_document}

  defp validate_fetch_uri(%URI{scheme: "https", host: host}) when is_binary(host), do: :ok

  defp validate_fetch_uri(%URI{scheme: "http", host: host})
       when host in ["127.0.0.1", "localhost", "::1"],
       do: :ok

  defp validate_fetch_uri(_uri), do: {:error, :invalid_provider_uri}

  defp http_get(url) do
    request = {String.to_charlist(url), [{~c"accept", ~c"application/json"}]}

    http_options =
      [timeout: @http_timeout_ms, connect_timeout: @http_timeout_ms] ++ ssl_options(url)

    case :httpc.request(:get, request, http_options, body_format: :binary) do
      {:ok, {{_version, status, _reason}, _headers, body}} when status in 200..299 ->
        {:ok, body}

      {:ok, {{_version, _status, _reason}, _headers, _body}} ->
        {:error, :provider_http_error}

      {:error, _reason} ->
        {:error, :provider_unavailable}
    end
  end

  defp ssl_options("https://" <> _rest) do
    [
      ssl: [
        verify: :verify_peer,
        cacertfile: String.to_charlist(CAStore.file_path()),
        customize_hostname_check: [
          match_fun: :public_key.pkix_verify_hostname_match_fun(:https)
        ]
      ]
    ]
  end

  defp ssl_options(_url), do: []

  defp protected_header(token) do
    case String.split(token, ".", parts: 3) do
      [encoded_header, _payload, _signature] ->
        with {:ok, json} <- Base.url_decode64(encoded_header, padding: false),
             {:ok, header} <- Jason.decode(json),
             true <- is_map(header) do
          {:ok, header}
        else
          _ -> {:error, :invalid_token}
        end

      _ ->
        {:error, :invalid_token}
    end
  end

  defp validate_header(%{"alg" => alg, "kid" => kid}, allowed)
       when is_binary(alg) and is_binary(kid) and kid != "" do
    if alg in allowed, do: :ok, else: {:error, :unsupported_algorithm}
  end

  defp validate_header(_header, _allowed), do: {:error, :invalid_token}

  defp select_key(keys, kid) do
    case Enum.find(keys, fn key -> is_map(key) and key["kid"] == kid end) do
      nil -> {:error, :unknown_signing_key}
      key -> {:ok, key}
    end
  end

  defp verify_signature(token, key_map, allowed_algorithms) do
    try do
      jwk = JOSE.JWK.from_map(key_map)

      case JOSE.JWT.verify_strict(jwk, allowed_algorithms, token) do
        {true, %JOSE.JWT{fields: fields}, _jws} when is_map(fields) ->
          {:ok, fields}

        _ ->
          {:error, :invalid_signature}
      end
    rescue
      _ -> {:error, :invalid_signature}
    end
  end

  defp validate_claims(claims, policy, now_unix) do
    skew = policy.clock_skew_seconds

    with true <- claims["iss"] == policy.issuer,
         true <- audience_matches?(claims["aud"], policy.audience),
         subject when is_binary(subject) and subject != "" <- claims["sub"],
         exp when is_integer(exp) <- claims["exp"],
         true <- exp > now_unix - skew,
         :ok <- validate_not_before(claims["nbf"], now_unix, skew),
         :ok <- validate_issued_at(claims["iat"], now_unix, skew) do
      :ok
    else
      false -> {:error, :invalid_claims}
      _ -> {:error, :invalid_claims}
    end
  end

  defp audience_matches?(audience, expected) when is_binary(audience), do: audience == expected

  defp audience_matches?(audiences, expected) when is_list(audiences) do
    expected in audiences
  end

  defp audience_matches?(_audience, _expected), do: false

  defp validate_not_before(nil, _now, _skew), do: :ok

  defp validate_not_before(value, now, skew) when is_integer(value) do
    if value <= now + skew, do: :ok, else: {:error, :invalid_claims}
  end

  defp validate_not_before(_value, _now, _skew), do: {:error, :invalid_claims}

  defp validate_issued_at(nil, _now, _skew), do: :ok

  defp validate_issued_at(value, now, skew) when is_integer(value) do
    if value <= now + skew, do: :ok, else: {:error, :invalid_claims}
  end

  defp validate_issued_at(_value, _now, _skew), do: {:error, :invalid_claims}

  defp profile_id(policy), do: policy.issuer <> "|" <> policy.client_id
end
