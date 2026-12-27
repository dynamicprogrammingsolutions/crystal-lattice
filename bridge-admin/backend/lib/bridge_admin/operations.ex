defmodule BridgeAdmin.Operations do
  @moduledoc "Signed, single-use commands to the managed Authentik flows."
  alias BridgeAdmin.{Identity, Sessions}
  @invite_actions ~w(copy resend revoke)
  @review_actions ~w(approve decline notify)
  @uuid ~r/\A[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\z/
  @spec validate(String.t(), map()) :: :ok | :invalid
  def validate("list", args) when args == %{}, do: :ok

  def validate("invite", %{"email" => address, "days" => days, "delivery" => "link"} = args)
      when map_size(args) == 3 and is_binary(address) and byte_size(address) <= 254 and
             days in [1, 7, 14, 30] do
    if Regex.match?(~r/\A[^\s@]+@[^\s@]+\z/u, address), do: :ok, else: :invalid
  end

  def validate("invite", %{"username" => username, "days" => days, "delivery" => "link"} = args)
      when map_size(args) == 3 and is_binary(username) and days in [1, 7, 14, 30] do
    if Regex.match?(~r/\A[\p{L}\p{N}_.+-]{1,150}\z/u, username), do: :ok, else: :invalid
  end

  def validate(action, %{"id" => id} = args)
      when map_size(args) == 1 and is_binary(id) and action in @invite_actions do
    if Regex.match?(~r/\Acl-portal-[0-9a-f]{32}\z/, id), do: :ok, else: :invalid
  end

  def validate(action, %{"id" => id} = args)
      when map_size(args) == 1 and is_binary(id) and action in ["enable", "disable"] do
    if Regex.match?(@uuid, id), do: :ok, else: :invalid
  end

  def validate(action, %{"id" => id, "review" => ref} = args)
      when map_size(args) == 2 and is_binary(id) and is_binary(ref) and action in @review_actions do
    if Regex.match?(@uuid, id) and Regex.match?(~r/\A[0-9a-f]{32}\z/, ref),
      do: :ok,
      else: :invalid
  end

  def validate(_, _), do: :invalid

  defp sign(sub, action, args) do
    digest = :crypto.hash(:sha256, Identity.config(:token)) |> Base.encode16(case: :lower)

    payload =
      Jason.encode!(%{
        sub: sub,
        issued: System.system_time(:second),
        nonce: Sessions.random(),
        reader: digest,
        action: action,
        args: args
      })

    mac =
      :crypto.mac(:hmac, :sha256, Identity.config(:action_key), payload)
      |> Base.encode16(case: :lower)

    mac <> "." <> payload
  end

  @spec execute(String.t(), String.t(), map()) :: {:ok, map()} | :unavailable | :invalid
  def execute(sub, action, args) do
    with :ok <- validate(action, args), do: submit(sub, action, args)
  end

  # Deliberately separate from the public command validator.
  def profile(sub, pk) when is_integer(pk) and pk > 0 do
    case submit(sub, "profile", %{pk: pk}) do
      {:ok,
       %{"name" => name, "email" => email, "operator" => operator, "access" => access} = profile}
      when is_binary(name) and is_binary(email) and is_boolean(operator) and
             access in ~w(active pending declined disabled) ->
        # Older profiles may still be active during a coordinated upgrade.
        methods = Map.get(profile, "methods")

        if is_nil(methods) or
             (is_list(methods) and Enum.all?(methods, &(&1 in ~w(password apple google)))) do
          {:ok, Map.take(profile, ~w(name email operator access methods))}
        else
          :unavailable
        end

      {:ok, %{"error" => "denied"}} ->
        :denied

      _ ->
        :unavailable
    end
  end

  defp submit(sub, action, args) do
    url =
      Identity.config(:identity) <>
        "/api/v3/flows/executor/crystal-admin-" <> action <> "/?query="

    req =
      Req.new(
        url: url,
        auth: {:bearer, Identity.config(:token)},
        redirect: false,
        retry: false,
        receive_timeout: 12_000,
        connect_options: [transport_opts: Identity.tls()]
      )

    submit = %{component: "ak-stage-prompt", command: sign(sub, action, args)}
    # Isolate each flow session. Follow only the same fixed executor endpoint.
    with {:ok,
          %Req.Response{status: 200, body: %{"fields" => [%{"field_key" => "command"}]}} = first} <-
           Req.get(req),
         {:ok, second} <- Req.post(req, json: submit, headers: cookies([first])),
         {:ok,
          %Req.Response{
            status: 200,
            body: %{"fields" => [%{"field_key" => "result", "initial_value" => result}]}
          }} <- finish(req, first, second),
         {:ok, body} when is_map(body) <- Jason.decode(result) do
      {:ok, body}
    else
      _ -> :unavailable
    end
  end

  defp finish(req, first, %{status: code} = second) when code in [302, 303],
    do: Req.get(req, headers: cookies([first, second]))

  defp finish(_, _, response), do: {:ok, response}

  defp cookies(responses) do
    pairs =
      for r <- responses,
          raw <- Req.Response.get_header(r, "set-cookie"),
          [key, val] <- [String.split(hd(String.split(raw, ";", parts: 2)), "=", parts: 2)],
          key in ["authentik_session", "authentik_csrf"],
          into: %{},
          do: {key, val}

    [{"cookie", Enum.map_join(pairs, "; ", fn {k, v} -> k <> "=" <> v end)}]
  end
end
