#!/usr/bin/env bash
# Update a prepared Compose project without restarting unrelated services.
set -euo pipefail

target=${1:-bridge}
[[ "$target" == bridge || "$target" == authentik ]] || exit 2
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
revision=$(git -C "$repo_root" rev-parse --verify "${BRIDGE_DEPLOY_REVISION:-HEAD}^{commit}")
blueprints=deploy/authentik/blueprints
if [[ "$target" == authentik ]]; then
  files=(crystal-lattice-login.yaml crystal-bridge.yaml)
  # Only overwrite a known repository version. Unknown edits require review.
  known="$stage/known"
  for file in "${files[@]}"; do
    path="bridge-elixir/$blueprints/$file"
    git -C "$repo_root" diff --quiet HEAD -- "$path" || {
      echo "Commit changes to $path before deploying Authentik." >&2
      exit 2
    }
    git -C "$repo_root" show "$revision:$path" >"$stage/$file"
    [[ -s "$stage/$file" ]]
    git -C "$repo_root" log --format=%H "$revision" -- "$path" |
      while read -r commit; do
        if git -C "$repo_root" cat-file -e "$commit:$path" 2>/dev/null; then
          git -C "$repo_root" show "$commit:$path" | shasum -a 512 | sed "s/ -$/ $file/"
        fi
      done >>"$known"
  done
else
  git -C "$repo_root" archive "$revision:bridge-elixir" | tar -xf - -C "$stage"
  [[ -s "$stage/$compose_file" ]] || { echo 'Compose file is absent from the committed source.' >&2; exit 2; }
fi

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
if [[ $target == authentik && ! -f \"\$source_dir/.bridge-sync-source\" ]]; then
  echo 'Authentik requires an existing bridge sync project.' >&2
  exit 1
fi
mkdir -p \"\$source_dir\"
if [[ ! -f \"\$source_dir/.bridge-sync-source\" ]]; then
  [[ -z \"\$(find \"\$source_dir\" -mindepth 1 -maxdepth 1 -print -quit)\" ]] ||
    { echo 'Refusing to replace a nonempty directory not owned by bridge sync.' >&2; exit 1; }
  printf '%s\n' $(quote "$BRIDGE_COMPOSE_PROJECT") >\"\$source_dir/.bridge-sync-source\"
fi
[[ \"\$(cat \"\$source_dir/.bridge-sync-source\")\" == $(quote "$BRIDGE_COMPOSE_PROJECT") ]] ||
  { echo 'Source directory belongs to another Compose project.' >&2; exit 1; }
if [[ -d \"\$source_dir/$blueprints\" ]]; then echo preserve-blueprints; fi
if [[ -d \"\$source_dir/deploy/authentik/portal\" ]]; then echo preserve-portal; fi
"
# Values in the assembled remote command are quoted above.
# shellcheck disable=SC2029
layout="$("${ssh_cmd[@]}" "$BRIDGE_REMOTE" "$preflight")"

compose_args="-p $(quote "$BRIDGE_COMPOSE_PROJECT") --env-file $(quote "$BRIDGE_REMOTE_ENV_FILE") -f $(quote "$compose_file")"
if [[ -n "$override" ]]; then
  compose_args+=" -f $(quote "$override")"
fi

if [[ "$target" == authentik ]]; then
  manifest="$(cd "$stage" && shasum -a 512 "${files[@]}")"
  # The remote shell reads the two-file archive on stdin. Keep it separate
  # from the Compose commands and out of the watched paths until verified.
  remote="set -euo pipefail
cd $(quote "$source_dir")
manifest=$(quote "$manifest")
known=$(quote "$(cat "$known")")
live=$(quote "$blueprints")
files=($(printf '%q ' "${files[@]}"))
compose=(docker compose $compose_args)
"
  remote+=$(cat <<'REMOTE'
  umask 077
  [[ "$(realpath "$live")" == "$(pwd -P)/$live" ]] || { echo 'Invalid blueprint directory.' >&2; exit 1; }
  for file in "${files[@]}"; do
    [[ -f "$live/$file" && ! -L "$live/$file" ]] || { echo "Missing or unsafe $file" >&2; exit 1; }
  done
  "${compose[@]}" config --quiet </dev/null
  # Both running services must see the prepared source, including custom overrides.
  current=$(cd "$live" && sha512sum "${files[@]}")
  while read -r digest file; do
    grep -Fxq "$digest  $file" <<<"$known" || {
      echo "Unrecognized remote $file. Check local Git history and review host changes before updating." >&2
      exit 1
    }
  done <<<"$current"
  for service in authentik-worker authentik-server; do
    "${compose[@]}" exec -T -w /blueprints/custom "$service" sha512sum -c - <<<"$current" >/dev/null
  done
  incoming=$(mktemp -d "$live/.incoming.XXXXXXXX")
  trap 'rm -rf "$incoming"' EXIT
  tar -xf - -C "$incoming" "${files[@]}"
  (cd "$incoming" && sha512sum -c - <<<"$manifest" >/dev/null)
  if ! (cd "$live" && sha512sum -c - <<<"$manifest" >/dev/null 2>&1); then
    backup=$(mktemp -d ../authentik-blueprints.XXXXXXXX)
    for file in "${files[@]}"; do cp -p "$live/$file" "$backup/"; done
    echo "Previous blueprints saved in $(realpath "$backup")"
    for file in "${files[@]}"; do
      chmod 644 "$incoming/$file"
      mv "$incoming/$file" "$live/$file"
    done
    # Linux watchers can miss a rename. Publish a modification on the final files.
    for file in "${files[@]}"; do touch "$live/$file"; done
  else
    echo 'Managed blueprints are unchanged.'
  fi
  # Check the expected hashes in the running server and in the worker's
  # reconciliation records. A successful upload alone does not mean login works.
  echo 'Checking Authentik blueprint status...'
  if ! "${compose[@]}" exec -T authentik-server ak shell 2>&1 <<'PY' | grep -Fx AUTHENTIK_BLUEPRINTS_APPLIED >/dev/null
from hashlib import sha512
from time import monotonic, sleep
from authentik.blueprints.models import BlueprintInstance

paths = ['custom/crystal-lattice-login.yaml', 'custom/crystal-bridge.yaml']
deadline = monotonic() + 180
while monotonic() < deadline:
    rows = BlueprintInstance.objects.filter(path__in=paths, enabled=True)
    if len(rows) == len(paths) and all(
        row.status == 'successful' and row.last_applied_hash == sha512(row.retrieve().encode()).hexdigest()
        for row in rows
    ):
        print('AUTHENTIK_BLUEPRINTS_APPLIED')
        break
    sleep(2)
else:
    raise SystemExit(1)
PY
  then
    echo 'Could not verify both blueprints. Check the Authentik worker and blueprint status.' >&2
    exit 1
  fi
  "${compose[@]}" exec -T -w /blueprints/custom authentik-server sha512sum -c - <<<"$manifest" >/dev/null
  (cd "$live" && sha512sum -c - <<<"$manifest")
REMOTE
)
  # shellcheck disable=SC2029
  COPYFILE_DISABLE=1 tar -C "$stage" -cf - "${files[@]}" | "${ssh_cmd[@]}" "$BRIDGE_REMOTE" "$remote"
else
  rsync_args=(-az --delete --exclude=.bridge-sync-source)
  # Seed new hosts once. A running worker watches this directory, including
  # operator-managed files which rsync --delete must never replace or remove.
  if [[ "$layout" == *preserve-blueprints* ]]; then
    rsync_args+=("--exclude=/$blueprints/")
  fi
  # Portal policies and their Compose overlay must roll forward together
  # with the matching Phoenix image, independently of relay-only updates.
  if [[ "$layout" == *preserve-portal* ]]; then
    rsync_args+=("--exclude=/deploy/authentik/portal/")
  fi
  if [[ -n "${SSH_OPTS:-}" ]]; then
    rsync_args+=(-e "ssh ${SSH_OPTS}")
  fi
  rsync "${rsync_args[@]}" "$stage/" "$BRIDGE_REMOTE:$(quote "$source_dir/")"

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
fi

public_url="${BRIDGE_PUBLIC_URL%/}"
curl -fsS --max-time 30 "$public_url/health" >/dev/null
curl -fsS --max-time 30 "$public_url/bridge/v1/capabilities" |
  python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("protocol_version") == 1 else "Public bridge does not advertise HTTP v1")'
if [[ "$target" == authentik ]]; then
  issuer=$(curl -fsS --max-time 30 "$public_url/bridge/v1/authentication" | python3 -c '
import json, sys
from urllib.parse import urlsplit
auth = json.load(sys.stdin)["authentication"]
issuer = auth.get("issuer", "")
url = urlsplit(issuer)
if auth.get("mode") != "oidc" or not url.hostname or url.username or url.password or url.query or url.fragment:
    sys.exit("Expected a public bridge OIDC issuer")
if url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")):
    sys.exit("Expected an HTTPS issuer or a loopback test issuer")
print(issuer)')
  curl -fsS --max-time 30 "${issuer%/}/.well-known/openid-configuration" |
    python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("issuer") == sys.argv[1] else "Public issuer mismatch")' "$issuer"
  echo "Authentik blueprints verified for $issuer at ${revision:0:12}"
else
  echo "Bridge redeployed to $public_url"
fi
