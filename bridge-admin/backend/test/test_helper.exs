ExUnit.start()
Application.put_env(:bridge_admin, :origin, "https://admin.example.org")
Application.put_env(:bridge_admin, :bridge, "https://bridge.example.org")
Application.put_env(:bridge_admin, :identity, "https://identity.example.org")
