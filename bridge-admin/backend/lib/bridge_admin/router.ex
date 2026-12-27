defmodule BridgeAdmin.Router do
  use Phoenix.Router, helpers: false
  alias BridgeAdmin.PortalController
  get("/health", PortalController, :health)
  get("/login", PortalController, :login)
  get("/register", PortalController, :register)
  get("/auth/login", PortalController, :login)
  get("/auth/callback", PortalController, :callback)
  get("/api/session", PortalController, :session)
  post("/api/operations/:action", PortalController, :operation)
  post("/api/logout", PortalController, :logout)
  get("/", PortalController, :page)

  for path <- PortalController.destinations() do
    get(path, PortalController, :page)
  end

  get("/welcome", PortalController, :page)
  get("/request-received", PortalController, :page)
  get("/api/public", PortalController, :public)
end
