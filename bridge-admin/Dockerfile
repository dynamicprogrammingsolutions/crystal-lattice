FROM public.ecr.aws/docker/library/node:22-bookworm-slim AS browser
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM public.ecr.aws/docker/library/elixir:1.19-alpine AS builder
WORKDIR /app
ENV MIX_ENV=prod
RUN apk add --no-cache git build-base && mix local.hex --force && mix local.rebar --force
COPY backend/mix.* ./
COPY backend/config ./config
RUN mix deps.get --only prod && mix deps.compile
COPY backend/lib ./lib
COPY --from=browser /app/backend/priv/static ./priv/static
RUN mix release

FROM public.ecr.aws/docker/library/alpine:3.24
RUN apk add --no-cache libstdc++ ncurses-libs openssl ca-certificates && adduser -D -u 10001 portal
WORKDIR /app
COPY --from=builder /app/_build/prod/rel/bridge_admin ./
ENV RELEASE_DISTRIBUTION=none ERL_CRASH_DUMP=/dev/null
USER portal
EXPOSE 4100
HEALTHCHECK --interval=10s --timeout=4s --retries=6 CMD wget -qO- http://127.0.0.1:4100/health >/dev/null || exit 1
CMD ["bin/bridge_admin", "start"]
