defmodule BridgeAdmin.PortalController do
  use Phoenix.Controller, formats: [:json], log: false
  alias BridgeAdmin.{Identity, Sessions}
  @login "__Host-cl-login"
  @session "__Host-cl-admin"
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

  def public(conn, _) do
    info = %{bridge: Identity.config(:bridge)}

    if Application.get_env(:bridge_admin, :registration, false),
      do:
        json(
          conn,
          Map.put(
            info,
            :registration,
            Identity.config(:identity) <> "/if/flow/crystal-bridge-request/"
          )
        ),
      else: json(conn, info)
  end

  def login(conn, _) do
    Sessions.take(conn.cookies[@login])

    review =
      case conn.query_params["review"] do
        value when is_binary(value) -> if Regex.match?(~r/\A[0-9a-f]{32}\z/, value), do: value
        _ -> nil
      end

    with {:ok, id, login} <- Sessions.login(review), {:ok, url} <- Identity.redirect(login) do
      conn |> put_resp_cookie(@login, id, [max_age: 300] ++ @cookie) |> redirect(external: url)
    else
      _ -> unavailable(conn)
    end
  end

  def callback(conn, _) do
    attempt = Sessions.take(conn.cookies[@login])
    conn = delete_resp_cookie(conn, @login, @cookie)

    with %{"code" => code, "state" => state} when is_binary(code) and is_binary(state) <-
           conn.query_params,
         %{state: expected} = login <- attempt,
         true <- Plug.Crypto.secure_compare(expected, state),
         {:ok, operator} <- Identity.exchange(code, login),
         {:ok, id, _} <- Sessions.issue(operator.sub) do
      Sessions.take(conn.cookies[@session])

      conn
      |> put_resp_cookie(@session, id, [max_age: 3600] ++ @cookie)
      |> redirect(to: if(login.review, do: "/?review=" <> login.review, else: "/"))
    else
      _ -> redirect(conn, to: "/?login=failed")
    end
  end

  def session(conn, _) do
    case Sessions.get(conn.cookies[@session]) do
      %{sub: sub, csrf: csrf} ->
        case Identity.operator(sub) do
          {:ok, operator} -> json(conn, %{name: operator.name, csrf: csrf})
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
    |> json(%{name: nil})
  end

  defp unavailable(conn),
    do: conn |> put_status(503) |> json(%{error: "Sign-in temporarily unavailable"})
end
