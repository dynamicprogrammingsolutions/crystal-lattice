defmodule Bridge.Capabilities do
  @moduledoc false

  def payload do
    %{
      protocol_version: 1,
      http_proxy: true,
      request_body_download: true,
      response_body_upload: true,
      modes: ["http", "hybrid"],
      authentication: %{
        version: 1,
        path: "/bridge/v1/authentication"
      }
    }
  end
end
