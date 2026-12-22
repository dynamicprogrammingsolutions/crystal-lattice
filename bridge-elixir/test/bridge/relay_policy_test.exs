defmodule Bridge.RelayPolicyTest do
  use ExUnit.Case, async: true
  alias Bridge.RelayPolicy

  test "untrusted metadata cannot change browser state or supply executable types" do
    for {type, expected} <- [
          {"text/html", "text/plain; charset=utf-8"},
          {"image/svg+xml", "text/plain; charset=utf-8"},
          {"application/javascript", "text/plain; charset=utf-8"},
          {"application/json; charset=utf-8", "application/json"},
          {"image/png", "application/octet-stream"}
        ] do
      headers =
        RelayPolicy.data_headers(%{
          "Content-Type" => type,
          "Set-Cookie" => "test=1",
          "Content-Security-Policy" => "",
          "Location" => "/"
        })
        |> Map.new()

      assert headers["content-type"] == expected
      assert headers["content-security-policy"] =~ "sandbox"
      refute headers["set-cookie"]
      refute headers["location"]
    end
  end
end
