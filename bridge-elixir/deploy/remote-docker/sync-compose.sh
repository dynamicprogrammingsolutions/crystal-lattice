#!/usr/bin/env bash
# Redeploy one service in an already configured remote Compose project.
set -euo pipefail

for name in BRIDGE_REMOTE BRIDGE_REMOTE_DIR BRIDGE_COMPOSE_PROJECT BRIDGE_REMOTE_ENV_FILE BRIDGE_PUBLIC_URL; do
  if [[ -z "${!name:-}" ]]; then
    echo "Missing required environment variable: $name" >&2
    exit 2
  fi
done

source_dir="${BRIDGE_REMOTE_DIR%/}"
compose_file="${BRIDGE_COMPOSE_FILE:-deploy/authentik/compose.yml}"
override="${BRIDGE_COMPOSE_OVERRIDE:-}"
if [[ "$source_dir" != /* || "$source_dir" == / || "$BRIDGE_REMOTE_ENV_FILE" != /* ||
      "$compose_file" == /* || "$compose_file" == *..* ||
      ( -n "$override" && "$override" != /* ) ]]; then
  echo 'Use an absolute dedicated source directory, absolute private file paths and a relative Compose file.' >&2
  exit 2
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
stage="$(mktemp -d -t bridge-sync.XXXXXX)"
trap 'rm -rf "$stage"' EXIT
# Only committed application files: never upload local credentials/runtime data.
git -C "$repo_root" archive HEAD:bridge-elixir | tar -xf - -C "$stage"
[[ -s "$stage/$compose_file" ]] || { echo 'Compose file is absent from the committed source.' >&2; exit 2; }

ssh_cmd=(ssh)
if [[ -n "${SSH_OPTS:-}" ]]; then
  # Retain the existing deployer's SSH_OPTS interface.
  # shellcheck disable=SC2206
  ssh_cmd+=(${SSH_OPTS})
fi
quote() { printf '%q' "$1"; }

preflight="
set -euo pipefail
source_dir=\$(realpath -m $(quote "$source_dir"))
[[ \"\$source_dir\" != / && \"\$source_dir\" != \"\$HOME\" ]]
for path in $(quote "$BRIDGE_REMOTE_ENV_FILE") $(quote "$override"); do
  [[ -n \"\$path\" ]] || continue
  path=\$(realpath -m \"\$path\")
  [[ -s \"\$path\" ]] || { echo 'Private Compose configuration is missing.' >&2; exit 1; }
  case \"\$path\" in \"\$source_dir\"|\"\$source_dir\"/*)
    echo 'Private Compose files must be outside the synced source directory.' >&2; exit 1 ;;
  esac
done
mkdir -p \"\$source_dir\"
if [[ ! -f \"\$source_dir/.bridge-sync-source\" ]]; then
  [[ -z \"\$(find \"\$source_dir\" -mindepth 1 -maxdepth 1 -print -quit)\" ]] ||
    { echo 'Refusing to replace a nonempty directory not owned by bridge sync.' >&2; exit 1; }
  printf '%s\n' $(quote "$BRIDGE_COMPOSE_PROJECT") >\"\$source_dir/.bridge-sync-source\"
fi
[[ \"\$(cat \"\$source_dir/.bridge-sync-source\")\" == $(quote "$BRIDGE_COMPOSE_PROJECT") ]] ||
  { echo 'Source directory belongs to another Compose project.' >&2; exit 1; }
"
# Values in the assembled remote command are quoted above.
# shellcheck disable=SC2029
"${ssh_cmd[@]}" "$BRIDGE_REMOTE" "$preflight"

rsync_args=(-az --delete --exclude=.bridge-sync-source)
if [[ -n "${SSH_OPTS:-}" ]]; then
  rsync_args+=(-e "ssh ${SSH_OPTS}")
fi
rsync "${rsync_args[@]}" "$stage/" "$BRIDGE_REMOTE:$(quote "$source_dir/")"

compose_args="-p $(quote "$BRIDGE_COMPOSE_PROJECT") --env-file $(quote "$BRIDGE_REMOTE_ENV_FILE") -f $(quote "$compose_file")"
if [[ -n "$override" ]]; then
  compose_args+=" -f $(quote "$override")"
fi
redeploy="
set -euo pipefail
cd $(quote "$source_dir")
export COMPOSE_PARALLEL_LIMIT=1
docker compose $compose_args config --quiet
docker compose $compose_args build bridge
docker compose $compose_args up -d --no-deps --wait bridge
"
# shellcheck disable=SC2029
"${ssh_cmd[@]}" "$BRIDGE_REMOTE" "$redeploy"

public_url="${BRIDGE_PUBLIC_URL%/}"
curl -fsS --max-time 30 "$public_url/health" >/dev/null
curl -fsS --max-time 30 "$public_url/bridge/v1/capabilities" |
  python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("protocol_version") == 1 else "Public bridge does not advertise HTTP v1")'
echo "Bridge redeployed to $public_url"