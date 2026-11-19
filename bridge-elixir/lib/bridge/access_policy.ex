defmodule Bridge.AccessPolicy do
  @moduledoc false

  use Agent

  @default_scopes ["openid", "profile", "email", "offline_access"]
  @default_algorithms ["RS256"]

  defstruct [
    :mode,
    :pairing_mode,
    :server_token,
    :issuer,
    :client_id,
    :audience,
    :scopes,
    :allowed_algorithms,
    :clock_skew_seconds,
    :access_token_ttl_seconds
  ]

  @type mode :: :local_open | :static_server_token | :oidc
  @type pairing_mode :: :required | :disabled
  @type t :: %__MODULE__{
          mode: mode(),
          pairing_mode: pairing_mode(),
          server_token: String.t() | nil,
          issuer: String.t() | nil,
          client_id: String.t() | nil,
          audience: String.t() | nil,
          scopes: [String.t()],
          allowed_algorithms: [String.t()],
          clock_skew_seconds: non_neg_integer(),
          access_token_ttl_seconds: pos_integer()
        }

  def start_link(_opts) do
    Agent.start_link(fn -> load!() end, name: __MODULE__)
  end

  @spec current() :: t()
  def current do
    Agent.get(__MODULE__, & &1)
  end

  @spec descriptor() :: map()
  def descriptor do
    current() |> descriptor()
  end

  @spec descriptor(t()) :: map()
  def descriptor(%__MODULE__{} = policy) do
    %{
      version: 1,
      authentication: authentication_descriptor(policy),
      pairing: %{mode: Atom.to_string(policy.pairing_mode)}
    }
  end

  @spec load(map()) :: {:ok, t()} | {:error, {String.t(), String.t()}}
  def load(env \\ System.get_env()) when is_map(env) do
    with {:ok, mode} <- parse_mode(env),
         {:ok, pairing_mode} <- parse_pairing_mode(env),
         :ok <- validate_pairing(mode, pairing_mode),
         {:ok, policy} <- build_policy(mode, pairing_mode, env) do
      {:ok, policy}
    end
  end

  @spec load!() :: t()
  def load! do
    case load() do
      {:ok, policy} ->
        policy

      {:error, {field, reason}} ->
        raise ArgumentError, "invalid bridge access policy: #{field} #{reason}"
    end
  end

  defp parse_mode(env) do
    case normalized(env, "BRIDGE_AUTH_MODE", "local_open") do
      "local_open" -> {:ok, :local_open}
      "static_server_token" -> {:ok, :static_server_token}
      "oidc" -> {:ok, :oidc}
      _ -> {:error, {"BRIDGE_AUTH_MODE", "must be local_open, static_server_token, or oidc"}}
    end
  end

  defp parse_pairing_mode(env) do
    case normalized(env, "BRIDGE_PAIRING_MODE", "required") do
      "required" -> {:ok, :required}
      "disabled" -> {:ok, :disabled}
      _ -> {:error, {"BRIDGE_PAIRING_MODE", "must be required or disabled"}}
    end
  end

  defp validate_pairing(:oidc, _pairing_mode), do: :ok
  defp validate_pairing(_mode, :required), do: :ok

  defp validate_pairing(_mode, :disabled) do
    {:error, {"BRIDGE_PAIRING_MODE", "can be disabled only when BRIDGE_AUTH_MODE=oidc"}}
  end

  defp build_policy(:local_open, pairing_mode, _env) do
    {:ok,
     %__MODULE__{
       mode: :local_open,
       pairing_mode: pairing_mode,
       scopes: [],
       allowed_algorithms: [],
       clock_skew_seconds: 0,
       access_token_ttl_seconds: 600
     }}
  end

  defp build_policy(:static_server_token, pairing_mode, env) do
    with {:ok, server_token} <- required(env, "BRIDGE_SERVER_TOKEN") do
      {:ok,
       %__MODULE__{
         mode: :static_server_token,
         pairing_mode: pairing_mode,
         server_token: server_token,
         scopes: [],
         allowed_algorithms: [],
         clock_skew_seconds: 0,
         access_token_ttl_seconds: 600
       }}
    end
  end

  defp build_policy(:oidc, pairing_mode, env) do
    with {:ok, issuer} <- required(env, "BRIDGE_OIDC_ISSUER"),
         {:ok, client_id} <- required(env, "BRIDGE_OIDC_CLIENT_ID"),
         {:ok, audience} <- required(env, "BRIDGE_OIDC_AUDIENCE"),
         {:ok, algorithms} <- parse_algorithms(env),
         {:ok, clock_skew} <- parse_non_negative(env, "BRIDGE_OIDC_CLOCK_SKEW_SECONDS", 30),
         {:ok, access_ttl} <-
           parse_positive(env, "BRIDGE_OIDC_ACCESS_TOKEN_TTL_SECONDS", 600) do
      {:ok,
       %__MODULE__{
         mode: :oidc,
         pairing_mode: pairing_mode,
         issuer: issuer,
         client_id: client_id,
         audience: audience,
         scopes: parse_scopes(env),
         allowed_algorithms: algorithms,
         clock_skew_seconds: clock_skew,
         access_token_ttl_seconds: access_ttl
       }}
    end
  end

  defp parse_algorithms(env) do
    algorithms =
      env
      |> value("BRIDGE_OIDC_ALLOWED_ALGORITHMS")
      |> split_values(@default_algorithms)

    cond do
      algorithms == [] ->
        {:error, {"BRIDGE_OIDC_ALLOWED_ALGORITHMS", "must not be empty"}}

      Enum.any?(algorithms, &String.starts_with?(&1, "HS")) ->
        {:error, {"BRIDGE_OIDC_ALLOWED_ALGORITHMS", "must use asymmetric algorithms"}}

      true ->
        {:ok, algorithms}
    end
  end

  defp parse_scopes(env) do
    env
    |> value("BRIDGE_OIDC_SCOPES")
    |> split_values(@default_scopes)
  end

  defp split_values(nil, default), do: default
  defp split_values("", default), do: default

  defp split_values(raw, _default) do
    raw
    |> String.split(~r/[\s,]+/, trim: true)
    |> Enum.uniq()
  end

  defp parse_non_negative(env, field, default) do
    parse_integer(env, field, default, fn parsed -> parsed >= 0 end, "must be non-negative")
  end

  defp parse_positive(env, field, default) do
    parse_integer(env, field, default, fn parsed -> parsed > 0 end, "must be positive")
  end

  defp parse_integer(env, field, default, predicate, error) do
    raw = normalized(env, field, Integer.to_string(default))

    case Integer.parse(raw) do
      {parsed, ""} ->
        if predicate.(parsed), do: {:ok, parsed}, else: {:error, {field, error}}

      _ ->
        {:error, {field, "must be an integer"}}
    end
  end

  defp required(env, field) do
    case value(env, field) do
      nil -> {:error, {field, "is required"}}
      "" -> {:error, {field, "is required"}}
      value -> {:ok, value}
    end
  end

  defp normalized(env, field, default) do
    case value(env, field) do
      nil -> default
      "" -> default
      value -> value
    end
  end

  defp value(env, field) do
    case Map.get(env, field) do
      value when is_binary(value) -> String.trim(value)
      _ -> nil
    end
  end

  defp authentication_descriptor(%__MODULE__{mode: :local_open}) do
    %{mode: "local_open"}
  end

  defp authentication_descriptor(%__MODULE__{mode: :static_server_token}) do
    %{mode: "static_server_token"}
  end

  defp authentication_descriptor(%__MODULE__{mode: :oidc} = policy) do
    %{
      mode: "oidc",
      provider: "oidc",
      issuer: policy.issuer,
      client_id: policy.client_id,
      audience: policy.audience,
      scopes: policy.scopes,
      flows: %{
        authorization_code_pkce: true,
        device_authorization: true
      }
    }
  end
end
