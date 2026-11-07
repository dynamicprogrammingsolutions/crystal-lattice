#!/usr/bin/env bash
set -euo pipefail

if [ "${ALLOW_AWS_DEPLOY:-}" != "1" ]; then
  echo "Set ALLOW_AWS_DEPLOY=1 only after approving the concrete deployment." >&2
  exit 2
fi
: "${AWS_PROFILE:?Select an authorized local AWS profile}"
: "${WAITLIST_STACK_NAME:=crystal-lattice-mobile-waitlist}"
: "${WAITLIST_DAILY_SEND_LIMIT:=100}"
: "${WAITLIST_PREVIEW_ORIGIN:=}"
: "${WAITLIST_LAUNCH_DELETE_AT:=0}"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python_bin="${PYTHON:-python3}"
"$python_bin" "$script_dir/build.py"

enabled="$(aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-account \
  --query 'ProductionAccessEnabled && SendingEnabled' --output text)"
if [ "$enabled" != "True" ]; then
  echo "Production sending is not enabled in the selected account." >&2
  exit 2
fi
sender_ready="$(aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity support@dynamicprogrammingsolutions.com \
  --query 'VerifiedForSendingStatus' --output text)"
if [ "$sender_ready" != "True" ]; then
  echo "Complete explicit sender verification before configuration-set deployment." >&2
  exit 2
fi
dkim_ready="$(aws --profile "$AWS_PROFILE" --region us-west-2 sesv2 get-email-identity \
  --email-identity dynamicprogrammingsolutions.com \
  --query 'DkimAttributes.Status' --output text)"
if [ "$dkim_ready" != "SUCCESS" ]; then
  echo "Resolve effective DKIM authentication before deploying the waitlist." >&2
  exit 2
fi
sending_account="$(aws --profile "$AWS_PROFILE" --region us-west-2 sts get-caller-identity \
  --query Account --output text)"
identity_prefix="arn:aws:ses:us-west-2:${sending_account}:identity"
existing_identity="${WAITLIST_SENDER_IDENTITY_ARN:-${identity_prefix}/support@dynamicprogrammingsolutions.com}"
case "$existing_identity" in
  "${identity_prefix}/support@dynamicprogrammingsolutions.com"|"${identity_prefix}/dynamicprogrammingsolutions.com") ;;
  *) echo "Sender identity must belong to the selected account and approved sender/domain." >&2; exit 2 ;;
esac
aws --profile "$AWS_PROFILE" --region us-west-2 cloudformation validate-template \
  --template-body "file://$script_dir/.build/template.json" >/dev/null
aws --profile "$AWS_PROFILE" --region us-west-2 cloudformation deploy \
  --stack-name "$WAITLIST_STACK_NAME" \
  --template-file "$script_dir/.build/template.json" \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides \
    SenderIdentityArn="$existing_identity" \
    DailySendLimit="$WAITLIST_DAILY_SEND_LIMIT" \
    PreviewOrigin="$WAITLIST_PREVIEW_ORIGIN" \
    LaunchDeleteAt="$WAITLIST_LAUNCH_DELETE_AT" \
  --tags Project=crystal-lattice Component=mobile-waitlist
echo "Deployment completed. Inspect stack outputs privately before enabling the form."