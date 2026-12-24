defmodule BridgeAdmin.Identity do
  @moduledoc "Confidential portal client. Authentik maps hashed_user_id to the group's uid."
  @client "crystal-bridge-admin"
  @group "bridge-administrators"
  def config(key), do: Application.fetch_env!(:bridge_admin, key)

  def tls do
    ca =
      case Application.get_env(:bridge_admin, :ca) do
        nil -> [cacerts: :public_key.cacerts_get()]
        path -> [cacertfile: String.to_charlist(path)]
      end

    [
      verify: :verify_peer,
      customize_hostname_check: [match_fun: :public_key.pkix_verify_hostname_match_fun(:https)]
    ] ++ ca
  end

  defp request_opts, do: %{timeout: 10_000, ssl: tls()}

  def worker do
    {Oidcc.ProviderConfiguration.Worker,
     %{
       name: __MODULE__.Discovery,
       issuer: config(:identity) <> "/application/o/crystal-bridge-admin/",
       backoff_type: :exponential,
       provider_configuration_opts: %{request_opts: request_opts()}
     }}
  end

  defp oidc(login),
    do: %{
      nonce: login.nonce,
      pkce_verifier: login.verifier,
      require_pkce: true,
      redirect_uri: config(:origin) <> "/auth/callback",
      request_opts: request_opts()
    }

  def redirect(login, returning?) do
    opts =
      Map.merge(oidc(login), %{
        scopes: ["openid", "profile", "crystal_portal"],
        state: login.state
      })

    with {:ok, url} <-
           Oidcc.create_redirect_url(__MODULE__.Discovery, @client, config(:client_secret), opts) do
      login_url(config(:identity), IO.iodata_to_binary(url), returning?)
    else
      _ -> :unavailable
    end
  end

  # Use the managed brand's user-switch flow on first sign-in and after
  # explicit logout. Its relative next target retains the whole PKCE request.
  def login_url(origin, url, returning?) do
    with %URI{path: "/application/o/authorize/", query: query, fragment: nil} = uri
         when is_binary(query) <- URI.parse(url),
         ^origin <- URI.to_string(%{uri | path: nil, query: nil}),
         %{"code_challenge_method" => "S256", "client_id" => @client} <- URI.decode_query(query) do
      if returning? do
        {:ok, url}
      else
        next = URI.encode_query(%{"next" => uri.path <> "?" <> query})
        {:ok, origin <> "/if/flow/crystal-bridge-authentication/?" <> next}
      end
    else
      _ -> :unavailable
    end
  end

  def exchange(code, login) do
    opts =
      Map.merge(oidc(login), %{
        preferred_auth_methods: [:client_secret_basic],
        trusted_audiences: [@client],
        validate_azp: :client_id
      })

    case Oidcc.retrieve_token(code, __MODULE__.Discovery, @client, config(:client_secret), opts) do
      {:ok, %Oidcc.Token{id: %Oidcc.Token.Id{claims: %{"sub" => sub, "portal_user_id" => pk}}}}
      when is_binary(sub) and sub != "" and is_integer(pk) and pk > 0 ->
        {:ok, %{sub: sub, pk: pk}}

      _ ->
        :denied
    end
  end

  @spec operator(String.t()) :: {:ok, map()} | :denied | :unavailable
  def operator(sub) do
    with {:ok,
          %Req.Response{
            status: 200,
            body: %{
              "results" => [%{"name" => @group, "is_superuser" => false, "users_obj" => members}],
              "pagination" => %{"count" => 1}
            }
          }}
         when is_list(members) <-
           Req.get(config(:identity) <> "/api/v3/core/groups/",
             params: [name: @group, include_users: true],
             auth: {:bearer, config(:token)},
             connect_options: [transport_opts: tls()],
             redirect: false,
             retry: false,
             receive_timeout: 8000
           ) do
      member(members, sub)
    else
      _ -> :unavailable
    end
  end

  def member(members, sub) do
    case Enum.filter(members, &(&1["uid"] == sub and &1["is_active"] == true)) do
      [%{"username" => username, "name" => name}] ->
        {:ok, %{sub: sub, name: if(name in [nil, ""], do: username, else: name)}}

      _ ->
        :denied
    end
  end
end
