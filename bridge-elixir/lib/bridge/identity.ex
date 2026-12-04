defmodule Bridge.Identity do
  @moduledoc false

  defstruct [:profile, :profile_id, :issuer, :subject, :audience, :expires_at, :claims]

  @type role :: :server | :frontend
  @type t :: %__MODULE__{
          profile: :local_open | :static_server_token | :oidc,
          profile_id: String.t(),
          issuer: String.t() | nil,
          subject: String.t() | nil,
          audience: String.t() | nil,
          expires_at: DateTime.t() | nil,
          claims: map()
        }

  @spec authenticate(map(), role()) :: {:ok, t()} | {:error, atom()}
  def authenticate(credentials, role) when is_map(credentials) do
    case Bridge.AccessPolicy.current() do
      %Bridge.AccessPolicy{mode: :local_open} ->
        {:ok, compatibility_identity(:local_open)}

      %Bridge.AccessPolicy{mode: :static_server_token} = policy ->
        authenticate_static(policy, credentials, role)

      %Bridge.AccessPolicy{mode: :oidc} ->
        authenticate_oidc(credentials)
    end
  end

  @spec same_account?(t(), t()) :: boolean()
  def same_account?(
        %__MODULE__{profile: :oidc, issuer: issuer, subject: subject},
        %__MODULE__{profile: :oidc, issuer: issuer, subject: subject}
      )
      when is_binary(issuer) and is_binary(subject),
      do: true

  def same_account?(%__MODULE__{profile: profile}, %__MODULE__{profile: profile})
      when profile in [:local_open, :static_server_token],
      do: true

  def same_account?(_left, _right), do: false

  @spec account_bound?(t()) :: boolean()
  def account_bound?(%__MODULE__{profile: :oidc}), do: true
  def account_bound?(_identity), do: false

  defp authenticate_static(policy, credentials, :server) do
    candidate = Map.get(credentials, "server_token")

    if secure_compare(candidate, policy.server_token) do
      {:ok, compatibility_identity(:static_server_token)}
    else
      {:error, :invalid_server_token}
    end
  end

  defp authenticate_static(_policy, _credentials, :frontend) do
    {:ok, compatibility_identity(:static_server_token)}
  end

  defp authenticate_oidc(credentials) do
    case Map.get(credentials, "access_token") do
      token when is_binary(token) and token != "" ->
        case Bridge.OIDCVerifier.verify(token) do
          {:ok, identity} ->
            {:ok, identity}

          {:error, reason}
          when reason in [:provider_unavailable, :provider_http_error, :invalid_discovery] ->
            {:error, :identity_provider_unavailable}

          {:error, _reason} ->
            {:error, :invalid_token}
        end

      _ ->
        {:error, :authentication_required}
    end
  end

  defp compatibility_identity(profile) do
    %__MODULE__{
      profile: profile,
      profile_id: Atom.to_string(profile),
      claims: %{}
    }
  end

  defp secure_compare(left, right)
       when is_binary(left) and is_binary(right) and byte_size(left) == byte_size(right) do
    Plug.Crypto.secure_compare(left, right)
  rescue
    _ -> false
  end

  defp secure_compare(_left, _right), do: false
end
