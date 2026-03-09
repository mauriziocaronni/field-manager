#!/usr/bin/env bash
set -euo pipefail

# Force WXO embedded chat security OFF (anonymous demo mode).
# Requires .env with WO_API_KEY and WO_INSTANCE.

if [[ ! -f ".env" ]]; then
  echo "[WXO] .env not found, skipping unsecure setup."
  exit 0
fi

set -a
source .env
set +a

if [[ -z "${WO_API_KEY:-}" || -z "${WO_INSTANCE:-}" ]]; then
  echo "[WXO] WO_API_KEY or WO_INSTANCE missing, skipping unsecure setup."
  exit 0
fi

if ! command -v curl >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then
  echo "[WXO] curl/jq missing, skipping unsecure setup."
  exit 0
fi

TOKEN="$({
  curl -sS -X POST 'https://iam.cloud.ibm.com/identity/token' \
    -H 'Content-Type: application/x-www-form-urlencoded' \
    --data-urlencode 'grant_type=urn:ibm:params:oauth:grant-type:apikey' \
    --data-urlencode "apikey=${WO_API_KEY}" \
  | jq -r '.access_token // empty'
} 2>/dev/null)"

if [[ -z "${TOKEN}" ]]; then
  echo "[WXO] Unable to obtain IAM token, skipping unsecure setup."
  exit 0
fi

RESP="$({
  curl -sS -X POST \
    -H "Authorization: Bearer ${TOKEN}" \
    -H 'Content-Type: application/json' \
    --data '{"is_security_enabled":false}' \
    "${WO_INSTANCE}/v1/embed/secure/config"
} 2>/dev/null || true)"

if echo "${RESP}" | jq -e '.is_security_enabled == false' >/dev/null 2>&1; then
  echo "[WXO] Embedded chat set to unsecure demo mode (is_security_enabled=false)."
else
  echo "[WXO] Unable to confirm unsecure mode."
fi
