defmodule Bridge.AppChannel do
  use Phoenix.Channel
  require Logger

  defp safe_send(pid, message) do
    try do
      send(pid, message)
      :ok
    rescue
      ArgumentError ->
        :error
    end
  end

  defp http_timeout_ms() do
    case System.get_env("BRIDGE_HTTP_TIMEOUT_MS") do
      nil ->
        120_000

      "" ->
        120_000

      value ->
        case Integer.parse(value) do
          {n, _} when n > 0 -> n
          _ -> 120_000
        end
    end
  end

  defp max_pending_http_requests() do
    case System.get_env("BRIDGE_MAX_PENDING_HTTP_REQUESTS") do
      nil ->
        128

      "" ->
        128

      value ->
        case Integer.parse(value) do
          {n, _} when n > 0 -> n
          _ -> 128
        end
    end
  end

  defp pending_http_waiters(socket) do
    socket.assigns[:pending_http_waiters] || MapSet.new()
  end

  defp start_http_response_waiter(socket, request_id, server_pid, server_message) do
    waiters = pending_http_waiters(socket)

    if MapSet.size(waiters) >= max_pending_http_requests() do
      {:reply, {:error, %{reason: "too_many_requests"}}, socket}
    else
      channel_pid = self()
      socket_ref = socket_ref(socket)

      case Task.Supervisor.start_child(Bridge.HttpProxyTaskSupervisor, fn ->
             await_http_response(channel_pid, socket_ref, request_id, server_pid, server_message)
           end) do
        {:ok, _pid} ->
          socket = assign(socket, :pending_http_waiters, MapSet.put(waiters, request_id))
          {:noreply, socket}

        {:error, reason} ->
          Logger.warning(
            "bridge app failed to start response waiter request_id=#{request_id} reason=#{inspect(reason)}"
          )

          {:reply, {:error, %{reason: "internal_error"}}, socket}
      end
    end
  end

  defp await_http_response(channel_pid, socket_ref, request_id, server_pid, server_message) do
    topic = "tunnel:request:#{request_id}"
    Phoenix.PubSub.subscribe(Bridge.PubSub, topic)

    try do
      case safe_send(server_pid, server_message) do
        :ok ->
          monitor_ref = Process.monitor(channel_pid)
          await_http_response_loop(channel_pid, socket_ref, request_id, topic, monitor_ref)

        :error ->
          Phoenix.PubSub.unsubscribe(Bridge.PubSub, topic)

          send(channel_pid, {
            :http_response_reply,
            request_id,
            socket_ref,
            :error,
            %{reason: "server_not_found"}
          })
      end
    after
      send(channel_pid, {:http_response_waiter_done, request_id})
    end
  end

  defp await_http_response_loop(channel_pid, socket_ref, request_id, topic, monitor_ref) do
    receive do
      {:http_response, response} ->
        Phoenix.PubSub.unsubscribe(Bridge.PubSub, topic)
        Process.demonitor(monitor_ref, [:flush])
        send(channel_pid, {:http_response_reply, request_id, socket_ref, :ok, response})

      {:http_response_init, payload} ->
        send(channel_pid, {:http_response_push, request_id, "http_response_init", payload})
        await_http_response_loop(channel_pid, socket_ref, request_id, topic, monitor_ref)

      {:http_response_chunk, payload} ->
        send(channel_pid, {:http_response_push, request_id, "http_response_chunk", payload})
        await_http_response_loop(channel_pid, socket_ref, request_id, topic, monitor_ref)

      {:http_response_end, payload} ->
        Phoenix.PubSub.unsubscribe(Bridge.PubSub, topic)
        Process.demonitor(monitor_ref, [:flush])
        send(channel_pid, {:http_response_push, request_id, "http_response_end", payload})

        send(
          channel_pid,
          {:http_response_reply, request_id, socket_ref, :ok,
           %{type: "http_response_chunked", request_id: request_id}}
        )

      {:DOWN, ^monitor_ref, :process, ^channel_pid, _reason} ->
        Phoenix.PubSub.unsubscribe(Bridge.PubSub, topic)
    after
      http_timeout_ms() ->
        Phoenix.PubSub.unsubscribe(Bridge.PubSub, topic)
        Process.demonitor(monitor_ref, [:flush])

        Logger.warning(
          "bridge app request timed out while awaiting response request_id=#{request_id}"
        )

        send(channel_pid, {
          :http_response_reply,
          request_id,
          socket_ref,
          :error,
          %{reason: "timeout"}
        })
    end
  end

  @impl true
  def join("app:" <> client_id, params, socket) do
    case Bridge.Identity.authenticate(params, :frontend) do
      {:ok, identity} ->
        socket =
          socket
          |> assign(:client_id, client_id)
          |> assign(:identity, identity)

        schedule_identity_expiry(identity)
        {:ok, socket}

      {:error, reason} ->
        {:error, %{reason: Atom.to_string(reason)}}
    end
  end

  @impl true
  def handle_in("list_servers", _params, socket) do
    servers = Bridge.ServerRegistry.list_servers(socket_identity(socket))

    server_list =
      Enum.map(servers, fn server ->
        %{
          server_id: server.server_id,
          display_name: server.display_name,
          computer_name: server.computer_name,
          location: server.location
        }
      end)

    {:reply, {:ok, %{servers: server_list}}, socket}
  end

  @impl true
  def handle_in("get_capabilities", _params, socket) do
    {:reply,
     {:ok,
      %{
        capabilities: Bridge.Capabilities.payload(),
        authentication: Bridge.AccessPolicy.descriptor()
      }}, socket}
  end

  @impl true
  def handle_in("pair_request", %{"server_id" => server_id}, socket) do
    client_id = socket.assigns.client_id

    with :ok <- require_pairing_mode(:required),
         {:ok, _server} <-
           Bridge.ServerRegistry.authorize_server(server_id, socket_identity(socket)),
         {:ok, _code, expires_at} <-
           Bridge.PairingManager.create_pairing_request(server_id, client_id) do
      {:reply, {:ok, %{status: "requested", expires_at: DateTime.to_iso8601(expires_at)}}, socket}
    else
      {:error, reason} ->
        {:reply, {:error, %{reason: error_reason(reason)}}, socket}
    end
  end

  @impl true
  def handle_in("pair_submit", params, socket) do
    %{
      "server_id" => server_id,
      "code" => code
    } = params

    client_id = socket.assigns.client_id

    identity = socket_identity(socket)

    case Bridge.PairingManager.validate_code(server_id, client_id, code) do
      :ok ->
        case Bridge.ServerRegistry.authorize_server(server_id, identity) do
          {:ok, server_info} ->
            {:ok, pairing_token} =
              Bridge.PersistentPairingManager.create_or_get_token(
                server_id,
                client_id,
                identity
              )

            case Bridge.SessionManager.create_session(
                   server_id,
                   client_id,
                   server_info.node,
                   node(),
                   identity
                 ) do
              {:ok, session_id} ->
                socket = assign(socket, :session_id, session_id)
                Phoenix.PubSub.subscribe(Bridge.PubSub, "tunnel:app:#{client_id}")

                {:reply, {:ok, %{session_id: session_id, pairing_token: pairing_token}}, socket}

              {:error, :server_not_found} ->
                {:reply, {:error, %{reason: "server_not_found"}}, socket}

              {:error, reason} ->
                {:reply, {:error, %{reason: Atom.to_string(reason)}}, socket}
            end

          {:error, :server_not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}

          {:error, reason} ->
            {:reply, {:error, %{reason: error_reason(reason)}}, socket}
        end

      {:error, reason} ->
        {:reply, {:error, %{reason: Atom.to_string(reason)}}, socket}
    end
  end

  @impl true
  def handle_in("authorize_server", %{"server_id" => server_id}, socket) do
    client_id = socket.assigns.client_id
    identity = socket_identity(socket)

    with :ok <- require_pairing_mode(:disabled),
         {:ok, server_info} <- Bridge.ServerRegistry.authorize_server(server_id, identity),
         {:ok, pairing_token} <-
           Bridge.PersistentPairingManager.create_or_get_token(
             server_id,
             client_id,
             identity
           ),
         {:ok, session_id} <-
           Bridge.SessionManager.create_session(
             server_id,
             client_id,
             server_info.node,
             node(),
             identity
           ) do
      socket = assign(socket, :session_id, session_id)
      Phoenix.PubSub.subscribe(Bridge.PubSub, "tunnel:app:#{client_id}")

      {:reply, {:ok, %{session_id: session_id, pairing_token: pairing_token}}, socket}
    else
      {:error, reason} ->
        {:reply, {:error, %{reason: error_reason(reason)}}, socket}
    end
  end

  @impl true
  def handle_in("resume_session", %{"pairing_token" => token} = params, socket) do
    client_id = socket.assigns.client_id
    identity = socket_identity(socket)

    case Bridge.PersistentPairingManager.get_by_token(token) do
      {:ok, pairing} ->
        server_id_param = Map.get(params, "server_id")

        # If a server_id is provided by the client, ensure it matches the
        # stored pairing to avoid accidental mixes.
        if is_binary(server_id_param) and server_id_param != pairing.server_id do
          {:reply, {:error, %{reason: "server_mismatch"}}, socket}
        else
          claims = %{
            profile_id: pairing.profile_id,
            issuer: pairing.issuer,
            subject: pairing.subject
          }

          if not Bridge.PairingToken.matches_identity?(claims, identity) do
            {:reply, {:error, %{reason: "account_mismatch"}}, socket}
          else
            resume_pairing(pairing, client_id, socket)
          end
        end

      {:error, :not_found} ->
        {:reply, {:error, %{reason: "invalid_pairing_token"}}, socket}
    end
  end

  @impl true
  def handle_in("http_request", params, socket) do
    %{
      "request_id" => request_id,
      "session_id" => session_id,
      "method" => method,
      "path" => path,
      "headers" => headers,
      "body" => body
    } = params

    case Bridge.SessionManager.authorize_session(session_id, socket_identity(socket)) do
      {:ok, session} ->
        Bridge.SessionManager.update_activity(session_id)

        request = %{
          type: "http_request",
          request_id: request_id,
          method: method,
          path: path,
          headers: Bridge.RelayPolicy.application_request_headers(headers),
          body: body
        }

        case Bridge.ServerRegistry.get_server(session.server_id) do
          {:ok, server_info} ->
            start_http_response_waiter(
              socket,
              request_id,
              server_info.channel_pid,
              {:http_request, request}
            )

          {:error, :not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}
        end

      {:error, :not_found} ->
        {:reply, {:error, %{reason: "invalid_session"}}, socket}

      {:error, :account_mismatch} ->
        {:reply, {:error, %{reason: "account_mismatch"}}, socket}
    end
  end

  @impl true
  def handle_in("http_request_init", params, socket) do
    %{
      "request_id" => request_id,
      "session_id" => session_id,
      "method" => method,
      "path" => path,
      "headers" => headers
    } = params

    body_encoding = Map.get(params, "body_encoding")
    body_length_bytes = Map.get(params, "body_length_bytes")
    chunk_size_bytes = Map.get(params, "chunk_size_bytes")

    case Bridge.SessionManager.authorize_session(session_id, socket_identity(socket)) do
      {:ok, session} ->
        Bridge.SessionManager.update_activity(session_id)

        request = %{
          type: "http_request_init",
          request_id: request_id,
          method: method,
          path: path,
          headers: Bridge.RelayPolicy.application_request_headers(headers),
          body_encoding: body_encoding,
          body_length_bytes: body_length_bytes,
          chunk_size_bytes: chunk_size_bytes
        }

        case Bridge.ServerRegistry.get_server(session.server_id) do
          {:ok, server_info} ->
            case safe_send(server_info.channel_pid, {:http_request_init, request}) do
              :ok ->
                {:reply, {:ok, %{status: "accepted"}}, socket}

              :error ->
                {:reply, {:error, %{reason: "server_not_found"}}, socket}
            end

          {:error, :not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}
        end

      {:error, :not_found} ->
        {:reply, {:error, %{reason: "invalid_session"}}, socket}

      {:error, :account_mismatch} ->
        {:reply, {:error, %{reason: "account_mismatch"}}, socket}
    end
  end

  @impl true
  def handle_in("http_request_chunk", params, socket) do
    %{
      "request_id" => request_id,
      "session_id" => session_id,
      "seq" => seq,
      "chunk" => chunk
    } = params

    case Bridge.SessionManager.authorize_session(session_id, socket_identity(socket)) do
      {:ok, session} ->
        Bridge.SessionManager.update_activity(session_id)

        request = %{
          type: "http_request_chunk",
          request_id: request_id,
          seq: seq,
          chunk: chunk
        }

        case Bridge.ServerRegistry.get_server(session.server_id) do
          {:ok, server_info} ->
            case safe_send(server_info.channel_pid, {:http_request_chunk, request}) do
              :ok ->
                {:reply, {:ok, %{status: "accepted"}}, socket}

              :error ->
                {:reply, {:error, %{reason: "server_not_found"}}, socket}
            end

          {:error, :not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}
        end

      {:error, :not_found} ->
        {:reply, {:error, %{reason: "invalid_session"}}, socket}

      {:error, :account_mismatch} ->
        {:reply, {:error, %{reason: "account_mismatch"}}, socket}
    end
  end

  @impl true
  def handle_in("http_request_end", params, socket) do
    %{
      "request_id" => request_id,
      "session_id" => session_id,
      "final_seq" => final_seq
    } = params

    case Bridge.SessionManager.authorize_session(session_id, socket_identity(socket)) do
      {:ok, session} ->
        Bridge.SessionManager.update_activity(session_id)

        request = %{
          type: "http_request_end",
          request_id: request_id,
          final_seq: final_seq
        }

        case Bridge.ServerRegistry.get_server(session.server_id) do
          {:ok, server_info} ->
            start_http_response_waiter(
              socket,
              request_id,
              server_info.channel_pid,
              {:http_request_end, request}
            )

          {:error, :not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}
        end

      {:error, :not_found} ->
        {:reply, {:error, %{reason: "invalid_session"}}, socket}

      {:error, :account_mismatch} ->
        {:reply, {:error, %{reason: "account_mismatch"}}, socket}
    end
  end

  @impl true
  def handle_info({:http_response_push, _request_id, event, payload}, socket) do
    push(socket, event, payload)
    {:noreply, socket}
  end

  @impl true
  def handle_info({:http_response_reply, _request_id, socket_ref, status, payload}, socket) do
    reply(socket_ref, {status, payload})
    {:noreply, socket}
  end

  @impl true
  def handle_info({:http_response_waiter_done, request_id}, socket) do
    waiters = pending_http_waiters(socket)
    {:noreply, assign(socket, :pending_http_waiters, MapSet.delete(waiters, request_id))}
  end

  @impl true
  def handle_info({:identity_expired, expires_at}, socket) do
    case socket.assigns[:identity] do
      %Bridge.Identity{expires_at: ^expires_at} ->
        {:stop, :normal, socket}

      _ ->
        {:noreply, socket}
    end
  end

  @impl true
  def terminate(_reason, _socket) do
    :ok
  end

  defp resume_pairing(pairing, client_id, socket) do
    case Bridge.ServerRegistry.authorize_server(pairing.server_id, socket_identity(socket)) do
      {:ok, server_info} ->
        session_id_result =
          Bridge.SessionManager.create_session(
            pairing.server_id,
            client_id,
            server_info.node,
            node(),
            socket_identity(socket)
          )

        case session_id_result do
          {:ok, session_id} ->
            socket = assign(socket, :session_id, session_id)
            Phoenix.PubSub.subscribe(Bridge.PubSub, "tunnel:app:#{client_id}")

            {:reply, {:ok, %{session_id: session_id}}, socket}

          {:error, :server_not_found} ->
            {:reply, {:error, %{reason: "server_not_found"}}, socket}

          {:error, reason} ->
            {:reply, {:error, %{reason: Atom.to_string(reason)}}, socket}
        end

      {:error, :server_not_found} ->
        {:reply, {:error, %{reason: "server_not_found"}}, socket}

      {:error, reason} ->
        {:reply, {:error, %{reason: error_reason(reason)}}, socket}
    end
  end

  defp socket_identity(socket) do
    case socket.assigns[:identity] do
      %Bridge.Identity{} = identity ->
        identity

      _ ->
        {:ok, identity} = Bridge.Identity.authenticate(%{}, :frontend)
        identity
    end
  end

  defp require_pairing_mode(mode) do
    if Bridge.AccessPolicy.current().pairing_mode == mode do
      :ok
    else
      {:error, if(mode == :required, do: :pairing_disabled, else: :pairing_required)}
    end
  end

  defp schedule_identity_expiry(%Bridge.Identity{expires_at: %DateTime{} = expires_at}) do
    delay =
      expires_at
      |> DateTime.diff(DateTime.utc_now(), :millisecond)
      |> max(0)

    Process.send_after(self(), {:identity_expired, expires_at}, delay)
  end

  defp schedule_identity_expiry(_identity), do: :ok

  defp error_reason(reason) when is_atom(reason), do: Atom.to_string(reason)
  defp error_reason(reason), do: to_string(reason)
end
