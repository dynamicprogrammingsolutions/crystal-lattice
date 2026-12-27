import Config

if config_env() != :test do
  required = fn key ->
    value = System.fetch_env!(key)
    if String.trim(value) == "", do: raise("Missing #{key}")
    value
  end

  origin = fn key ->
    value = String.trim_trailing(required.(key), "/")

    case URI.new(value) do
      {:ok,
       %URI{scheme: "https", host: host, userinfo: nil, query: nil, fragment: nil, path: nil}}
      when is_binary(host) and host != "" ->
        value

      _ ->
        raise "Expected an HTTPS origin for #{key}"
    end
  end

  secret = required.("BRIDGE_ADMIN_SECRET")
  if byte_size(secret) < 64, do: raise("BRIDGE_ADMIN_SECRET must contain at least 64 bytes")

  action_key = required.("BRIDGE_ADMIN_ACTION_KEY")

  if byte_size(action_key) < 32 or
       action_key in [
         secret,
         required.("BRIDGE_ADMIN_CLIENT_SECRET"),
         required.("BRIDGE_ADMIN_API_TOKEN")
       ],
     do: raise("Use a separate portal action key of at least 32 bytes")

  config :bridge_admin, BridgeAdmin.Endpoint,
    http: [ip: {0, 0, 0, 0}, port: String.to_integer(System.get_env("PORT", "4100"))],
    secret_key_base: secret,
    server: true

  config :bridge_admin,
    registration: System.get_env("BRIDGE_ADMIN_OPEN_REGISTRATION") == "true",
    origin: origin.("BRIDGE_ADMIN_URL"),
    identity: origin.("AUTHENTIK_URL"),
    bridge: origin.("BRIDGE_PUBLIC_URL"),
    ca: System.get_env("BRIDGE_ADMIN_CA_FILE"),
    client_secret: required.("BRIDGE_ADMIN_CLIENT_SECRET"),
    action_key: action_key,
    token: required.("BRIDGE_ADMIN_API_TOKEN")
end
