defmodule Bridge.RelayPolicy do
  @moduledoc "Credential and browser boundaries for bridge relay traffic."
  def shared?, do: System.get_env("BRIDGE_SHARED_ORIGIN") == "true"

  # Application Authorization is independent of bridge credentials. The
  # legacy channel carries a map, while HTTP supplies a list of pairs.
  def application_request_headers(headers) when is_map(headers) or is_list(headers) do
    for {name, value} <- headers,
        is_binary(name),
        String.downcase(name) not in ["x-crystal-bridge-access-token", "x-crystal-bridge-token"],
        into: %{},
        do: {name, value}
  end

  def application_request_headers(_headers), do: %{}

  # Only metadata needed for SDK decoding crosses from a connected server.
  # In particular, never interpret server-supplied cookies, redirects or proxy controls.
  def data_headers(headers) do
    types =
      for {name, value} <- headers,
          is_binary(name),
          is_binary(value),
          String.downcase(name) == "content-type",
          do: value

    [
      {"content-type", media_type(types)},
      {"content-security-policy", "sandbox; default-src 'none'; frame-ancestors 'none'"},
      {"x-content-type-options", "nosniff"},
      {"referrer-policy", "no-referrer"}
    ]
  end

  defp media_type([value]) do
    type = value |> String.split(";", parts: 2) |> hd() |> String.trim() |> String.downcase()

    cond do
      type == "application/json" ->
        "application/json"

      String.starts_with?(type, "text/") or
          String.contains?(type, ["xml", "javascript", "x-www-form-urlencoded"]) ->
        "text/plain; charset=utf-8"

      true ->
        "application/octet-stream"
    end
  end

  defp media_type(_), do: "application/octet-stream"
end
