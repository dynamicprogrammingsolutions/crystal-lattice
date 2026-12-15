defmodule BridgeAdmin.Errors do
  def render(_, _), do: %{error: "Request failed"}
end

defmodule BridgeAdmin.Endpoint do
  use Phoenix.Endpoint, otp_app: :bridge_admin
  plug(:headers)
  plug(Plug.Static, at: "/", from: :bridge_admin, only: ~w(assets))
  plug(BridgeAdmin.Router)

  defp headers(conn, _) do
    conn
    |> put_resp_header("x-content-type-options", "nosniff")
    |> put_resp_header("referrer-policy", "no-referrer")
    |> put_resp_header("cache-control", "no-store")
    |> put_resp_header(
      "content-security-policy",
      "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'self'"
    )
  end
end
