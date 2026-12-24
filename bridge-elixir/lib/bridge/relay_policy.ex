defmodule Bridge.RelayPolicy do
  @moduledoc "Browser boundary for a relay that shares its origin with a portal."
  def shared?, do: System.get_env("BRIDGE_SHARED_ORIGIN") == "true"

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
