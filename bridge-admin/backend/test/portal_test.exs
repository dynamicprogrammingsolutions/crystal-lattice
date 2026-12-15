defmodule BridgeAdmin.PortalTest do
  use ExUnit.Case, async: true
  import Plug.Test
  import Plug.Conn
  alias BridgeAdmin.{Endpoint, Sessions, Identity}
  defp call(conn), do: Endpoint.call(conn, Endpoint.init([]))
  defp request(method, path), do: conn(method, "https://admin.example.org" <> path)

  test "public setup exposes only the configured bridge" do
    conn = call(request(:get, "/api/public"))
    assert Jason.decode!(conn.resp_body) == %{"bridge" => "https://bridge.example.org"}
    assert get_resp_header(conn, "referrer-policy") == ["no-referrer"]
    assert get_resp_header(conn, "cache-control") == ["no-store"]
    assert call(request(:get, "/api/session")).resp_body |> Jason.decode!() == %{"name" => nil}
  end

  test "invalid authorization response consumes only its browser login and never creates an operator session" do
    {:ok, id, _} = Sessions.login()

    conn =
      request(:get, "/auth/callback?code=unused&state=wrong")
      |> put_req_cookie("__Host-cl-login", id)
      |> call()

    assert conn.status == 302
    assert get_resp_header(conn, "location") == ["/?login=failed"]
    refute Sessions.get(id)
    refute Map.has_key?(conn.resp_cookies, "__Host-cl-admin")
  end

  test "parallel callbacks can consume a login only once" do
    {:ok, id, login} = Sessions.login()
    results = 1..8 |> Task.async_stream(fn _ -> Sessions.take(id) end) |> Enum.to_list()
    assert Enum.count(results, &(&1 == {:ok, login})) == 1
    assert login.verifier != login.state and login.nonce != login.state
  end

  test "logout requires same origin and session CSRF proof, then invalidates the session" do
    {:ok, id, session} = Sessions.issue("subject")

    logout = fn origin, csrf ->
      request(:post, "/api/logout")
      |> put_req_cookie("__Host-cl-admin", id)
      |> put_req_header("origin", origin)
      |> put_req_header("x-csrf-token", csrf)
      |> call()
    end

    assert logout.("https://other.example.org", session.csrf).status == 403
    assert logout.(Identity.config(:origin), "wrong").status == 403
    assert Sessions.get(id) == session
    assert logout.(Identity.config(:origin), session.csrf).status == 200
    refute Sessions.get(id)
    assert logout.(Identity.config(:origin), session.csrf).status == 403
  end

  test "authorization follows the active, unique issuer subject" do
    member = %{"username" => "admin", "uid" => "123", "is_active" => true, "name" => "Alice"}
    assert Identity.member([member], "123") == {:ok, %{sub: "123", name: "Alice"}}
    assert Identity.member([%{member | "is_active" => false}], "123") == :denied
    assert Identity.member([member], "admin") == :denied
    assert Identity.member([member, member], "123") == :denied
    assert Identity.member([], "123") == :denied
  end
end
