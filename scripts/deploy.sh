#!/usr/bin/env bash
# Root deployment entry points. Package scripts own the actual deployment.
set -euo pipefail

component=${1:-}
case "$component" in
  bridge|authentik|portal) settings=bridge-deploy.env ;;
  cloud) settings=cloud-deploy.env ;;
  *) echo 'Usage: deploy.sh bridge|authentik|portal|cloud [--config FILE] [--sha COMMIT] [--check]' >&2; exit 2 ;;
esac
shift
config="${XDG_CONFIG_HOME:-$HOME/.config}/crystal-lattice/$settings"
commit=
check=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --config|--sha)
      [[ $# -ge 2 && -n "$2" ]] || { echo "$1 requires a value." >&2; exit 2; }
      if [[ $1 == --config ]]; then config=$2; else commit=$2; fi
      shift 2 ;;
    --check) check=1; shift ;;
    -h|--help)
      echo "Deploy $component using $config."
      echo 'Options: --config FILE, --sha COMMIT (bridge/identity/portal), --check (local configuration only).'
      exit 0 ;;
    *) echo "Unknown deployment option: $1" >&2; exit 2 ;;
  esac
done
[[ -r "$config" ]] || { echo "Missing deployment configuration: $config" >&2; exit 2; }
# Never complete an incomplete target file from an inherited deployment target.
for name in $(compgen -v); do
  case "$name" in BRIDGE_*|CLOUD_ORCHESTRATOR_*|SSH_OPTS|RSYNC_OPTS|SECRET_KEY_BASE|TRANSFER_PORT_START|TRANSFER_PORT_END) unset "$name" ;; esac
done
set -a
# A trusted operator-owned Bash file; it may source private target settings.
# shellcheck source=/dev/null
source "$config"
set +a
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
revision=$(git rev-parse --verify "${commit:-HEAD}^{commit}")
require() {
  local field
  for field in "$@"; do
    [[ -n ${!field:-} ]] || { echo "Set $field in $config." >&2; exit 2; }
  done
}
if [[ $component == cloud ]]; then
  [[ -z "$commit" ]] || { echo 'Cloud deployment uses the current checkout; --sha is not supported.' >&2; exit 2; }
  require CLOUD_ORCHESTRATOR_REMOTE CLOUD_ORCHESTRATOR_PUBLIC_URL
  remote=$CLOUD_ORCHESTRATOR_REMOTE
  services='cloud-orchestrator and runtime images (current checkout)'
else
  require BRIDGE_REMOTE BRIDGE_PUBLIC_URL
  remote=$BRIDGE_REMOTE
  export BRIDGE_DEPLOY_REVISION=$revision
  export BRIDGE_ADMIN_REVISION=$revision
  case "$component" in
    bridge)
      services=bridge
      if [[ -z ${BRIDGE_REMOTE_ENV_FILE:-} ]]; then
        require BRIDGE_TOKEN_SECRET
        [[ -z "$commit" ]] || { echo '--sha requires a prepared Compose project.' >&2; exit 2; }
      fi ;;
    authentik)
      require BRIDGE_REMOTE_DIR BRIDGE_REMOTE_ENV_FILE BRIDGE_COMPOSE_PROJECT BRIDGE_AUTHENTIK_PROFILE
      case "$BRIDGE_AUTHENTIK_PROFILE" in
        base) services='Authentik base blueprints' ;;
        portal)
          require BRIDGE_ADMIN_URL BRIDGE_ADMIN_IMAGE
          services='Authentik base, portal enrollment and provider profile' ;;
        *) echo "BRIDGE_AUTHENTIK_PROFILE must be base or portal in $config." >&2; exit 2 ;;
      esac ;;
    portal)
      require BRIDGE_REMOTE_DIR BRIDGE_REMOTE_ENV_FILE BRIDGE_COMPOSE_PROJECT BRIDGE_ADMIN_URL BRIDGE_ADMIN_IMAGE
      [[ ${BRIDGE_AUTHENTIK_PROFILE:-} == portal ]] || { echo "Set BRIDGE_AUTHENTIK_PROFILE=portal in $config." >&2; exit 2; }
      services=bridge-admin ;;
  esac
fi
printf 'Configuration: %s\nTarget: %s\nRevision: %s\nScope: %s\n' "$config" "$remote" "$revision" "$services"
[[ $check == 0 ]] || exit 0
case "$component" in
  bridge) exec bash bridge-elixir/deploy/remote-docker/deploy.sh ;;
  authentik)
    bash bridge-elixir/deploy/remote-docker/deploy.sh --authentik
    if [[ $BRIDGE_AUTHENTIK_PROFILE == portal ]]; then
      exec bash bridge-elixir/deploy/remote-docker/portal.sh identity
    fi ;;
  portal) exec bash bridge-elixir/deploy/remote-docker/portal.sh up ;;
  cloud) exec bash cloud-orchestrator/deploy/remote-docker/deploy.sh ;;
esac