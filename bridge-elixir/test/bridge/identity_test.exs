defmodule Bridge.IdentityTest do
  use ExUnit.Case, async: true

  test "matches only the same OIDC profile and subject" do
    first = %Bridge.Identity{
      profile: :oidc,
      profile_id: "issuer|client",
      issuer: "issuer",
      subject: "subject",
      claims: %{}
    }

    same = %{first | claims: %{"name" => "User"}}
    other_subject = %{first | subject: "other"}
    other_issuer = %{first | issuer: "other-issuer", profile_id: "other-issuer|client"}

    assert Bridge.Identity.same_account?(first, same)
    refute Bridge.Identity.same_account?(first, other_subject)
    refute Bridge.Identity.same_account?(first, other_issuer)
  end

  test "authenticated app and server channels stop at the assigned expiry" do
    expires_at = DateTime.add(DateTime.utc_now(), 60, :second)

    identity = %Bridge.Identity{
      profile: :oidc,
      profile_id: "issuer|client",
      issuer: "issuer",
      subject: "subject",
      expires_at: expires_at,
      claims: %{}
    }

    socket = %Phoenix.Socket{assigns: %{identity: identity}}

    assert {:stop, :normal, ^socket} =
             Bridge.AppChannel.handle_info(
               {:identity_expired, expires_at},
               socket
             )

    assert {:stop, :normal, ^socket} =
             Bridge.ServerChannel.handle_info(
               {:identity_expired, expires_at},
               socket
             )
  end
end
