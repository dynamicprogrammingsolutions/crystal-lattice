defmodule BridgeAdmin.PortalController do
  use Phoenix.Controller, formats: [:json], log: false
  alias BridgeAdmin.{Identity, Sessions}
  @login "__Host-cl-login"
  @session "__Host-cl-admin"
  # This flag can only request a confirmation screen. It carries no identity
  # and never authenticates the browser or authorizes a portal operation.
  @returning "__Host-cl-returning"
  @cookie [secure: true, http_only: true, same_site: "Lax", path: "/"]
  plug(:fetch_cookies)
  plug(:fetch_query_params)

  plug(
    Plug.Parsers,
    [parsers: [:json], json_decoder: Jason, length: 4096] when action == :operation
  )

  def page(conn, _),
    do:
      conn
      |> put_resp_content_type("text/html")
      |> send_file(200, Application.app_dir(:bridge_admin, "priv/static/index.html"))

  def health(conn, _), do: json(conn, %{status: "ok"})

  @member_paths ~w(/portal /portal/getting-started /portal/account)
  @admin_paths ~w(/admin /admin/users /admin/requests /admin/invitations)
  @destinations @member_paths ++ @admin_paths
  def destinations, do: @destinations
  defp registration?, do: Application.get_env(:bridge_admin, :registration, false)

  def public(conn, _) do
    info = %{bridge: Identity.config(:bridge)}
    json(conn, if(registration?(), do: Map.put(info, :registration, "/register"), else: info))
  end

  def register(conn, _) do
    if registration?(),
      do:
        redirect(conn, external: Identity.config(:identity) <> "/if/flow/crystal-bridge-request/"),
      else: redirect(conn, to: "/")
  end

  def destination(%{"review" => value}) when is_binary(value) do
    if Regex.match?(~r/\A[0-9a-f]{32}\z/, value),
      do: "/admin/requests?review=" <> value,
      else: "/portal"
  end

  def destination(%{"next" => path}) when path in @destinations, do: path
  def destination(_), do: "/portal"

  def login(conn, _) do
    Sessions.take(conn.cookies[@login])

    with {:ok, id, login} <- Sessions.login(destination(conn.query_params)),
         {:ok, url} <- Identity.redirect(login, conn.cookies[@returning] == "1") do
      conn |> put_resp_cookie(@login, id, [max_age: 300] ++ @cookie) |> redirect(external: url)
    else
      _ -> unavailable(conn)
    end
  end

  def callback(conn, _) do
    attempt = Sessions.take(conn.cookies[@login])
    conn = delete_resp_cookie(conn, @login, @cookie)

    # Plug's query map collapses repeated keys. Validate a single, unambiguous
    # callback before considering a code for exchange, including on denial.
    fields = URI.query_decoder(conn.query_string) |> Enum.group_by(&elem(&1, 0), &elem(&1, 1))

    with %{state: expected} = login <- attempt,
         %{"state" => [state]} <- fields,
         true <- Plug.Crypto.secure_compare(expected, state),
         false <- Map.has_key?(fields, "error"),
         %{"code" => [code]} when code != "" <- fields,
         true <-
           Map.get(fields, "iss") in [
             nil,
             [Identity.config(:identity) <> "/application/o/crystal-bridge-admin/"]
           ],
         {:ok, account} <- Identity.exchange(code, login),
         {:ok, id, _} <- Sessions.issue(account.sub, account.pk) do
      Sessions.take(conn.cookies[@session])

      conn
      |> put_resp_cookie(@session, id, [max_age: 3600] ++ @cookie)
      |> put_resp_cookie(@returning, "1", [max_age: 30 * 86_400] ++ @cookie)
      |> redirect(to: login.destination)
    else
      _ -> redirect(conn, to: "/?login=failed")
    end
  end

  def session(conn, _) do
    case Sessions.get(conn.cookies[@session]) do
      %{sub: sub, pk: pk, csrf: csrf} ->
        case BridgeAdmin.Operations.profile(sub, pk) do
          {:ok, profile} -> json(conn, Map.put(profile, "csrf", csrf))
          :denied -> clear(conn)
          :unavailable -> unavailable(conn)
        end

      nil ->
        json(conn, %{name: nil})
    end
  end

  defp authorize(conn) do
    with %{csrf: token, sub: sub} <- Sessions.get(conn.cookies[@session]),
         [origin] <- get_req_header(conn, "origin"),
         true <- origin == Identity.config(:origin),
         [submitted] <- get_req_header(conn, "x-csrf-token"),
         true <- Plug.Crypto.secure_compare(token, submitted) do
      {:ok, sub}
    else
      _ -> :denied
    end
  end

  def logout(conn, _) do
    case authorize(conn) do
      {:ok, _} -> clear(conn)
      _ -> denied(conn)
    end
  end

  def operation(conn, _) do
    action = conn.path_params["action"]

    with {:ok, sub} <- authorize(conn),
         :ok <- BridgeAdmin.Operations.validate(action, conn.body_params),
         {:ok, _} <- Identity.operator(sub),
         {:ok, result} <- BridgeAdmin.Operations.execute(sub, action, conn.body_params) do
      json(conn, result)
    else
      :invalid -> conn |> put_status(400) |> json(%{error: "invalid_input"})
      :denied -> denied(conn)
      _ -> unavailable(conn)
    end
  end

  defp denied(conn), do: conn |> put_status(403) |> json(%{error: "Action denied"})

  defp clear(conn) do
    Sessions.take(conn.cookies[@session])
    Sessions.take(conn.cookies[@login])

    conn
    |> delete_resp_cookie(@session, @cookie)
    |> delete_resp_cookie(@login, @cookie)
    |> delete_resp_cookie(@returning, @cookie)
    |> json(%{name: nil})
  end

  defp unavailable(conn),
    do: conn |> put_status(503) |> json(%{error: "Sign-in temporarily unavailable"})
end
