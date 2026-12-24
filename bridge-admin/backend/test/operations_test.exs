defmodule BridgeAdmin.OperationsTest do
  use ExUnit.Case, async: true
  alias BridgeAdmin.{Operations, Sessions, Endpoint}
  import Plug.Test
  import Plug.Conn
  @user "01234567-1234-1234-1234-000000000000"
  @ref String.duplicate("a", 32)
  test "only supported command shapes can be signed" do
    valid = %{"email" => "alice@example.org", "days" => 7, "delivery" => "link"}
    assert :ok = Operations.validate("invite", valid)
    assert :invalid = Operations.validate("invite", Map.delete(valid, "delivery"))
    assert :invalid = Operations.validate("invite", %{valid | "delivery" => "email"})
    assert :invalid = Operations.validate("invite", Map.put(valid, "flow", "unrelated"))
    assert :invalid = Operations.validate("invite", %{valid | "days" => 0})

    assert :invalid =
             Operations.validate("invite", %{
               valid
               | "email" => "alice@example.org\nother@example.org"
             })

    assert :ok =
             Operations.validate("invite", %{
               "username" => "Alice.1",
               "days" => 7,
               "delivery" => "link"
             })

    assert :invalid = Operations.validate("invite", Map.put(valid, "username", "alice"))

    for username <- ["", "user@example.org", "two names", String.duplicate("a", 151)] do
      assert :invalid =
               Operations.validate("invite", %{
                 "username" => username,
                 "days" => 7,
                 "delivery" => "link"
               })
    end

    assert :invalid = Operations.validate("add_user", %{"id" => @user})
    assert :ok = Operations.validate("copy", %{"id" => "cl-portal-" <> @ref})

    for action <- ~w(approve decline notify) do
      assert :ok = Operations.validate(action, %{"id" => @user, "review" => @ref})
      assert :invalid = Operations.validate(action, %{"id" => @user})
    end
  end

  test "a forged target or invalid browser proof stops before issuing a command" do
    {:ok, id, session} = Sessions.issue("subject", 1)

    send_command = fn csrf, origin ->
      conn(:post, "/api/operations/enable", Jason.encode!(%{id: @user, group: "other"}))
      |> put_req_header("content-type", "application/json")
      |> put_req_header("origin", origin)
      |> put_req_header("x-csrf-token", csrf)
      |> put_req_cookie("__Host-cl-admin", id)
      |> Endpoint.call(Endpoint.init([]))
    end

    assert send_command.(session.csrf, "https://admin.example.org").status == 400
    assert send_command.(session.csrf, "https://example.org").status == 403
    assert send_command.("bad", "https://admin.example.org").status == 403
  end
end
