#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${1:-/home/ubuntu/projects/paper-radar/.feishu_doc.env}"

if [ ! -f "$ENV_FILE" ]; then
  echo "[error] env file not found: $ENV_FILE" >&2
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

: "${FEISHU_APP_ID:?missing FEISHU_APP_ID}"
: "${FEISHU_APP_SECRET:?missing FEISHU_APP_SECRET}"
: "${FEISHU_WIKI_TOKEN:?missing FEISHU_WIKI_TOKEN}"

echo "[1/3] Getting tenant_access_token..."

TOKEN_JSON="$(
  curl -sS -X POST "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal" \
    -H "Content-Type: application/json" \
    -d "{\"app_id\":\"${FEISHU_APP_ID}\",\"app_secret\":\"${FEISHU_APP_SECRET}\"}"
)"

TOKEN_CODE="$(echo "$TOKEN_JSON" | jq -r '.code // empty')"
if [ "$TOKEN_CODE" != "0" ]; then
  echo "[error] failed to get tenant_access_token:" >&2
  echo "$TOKEN_JSON" | jq . >&2
  exit 1
fi

TENANT_ACCESS_TOKEN="$(echo "$TOKEN_JSON" | jq -r '.tenant_access_token')"

echo "[2/3] Resolving wiki token to real docx token..."

NODE_JSON="$(
  curl -sS -G "https://open.feishu.cn/open-apis/wiki/v2/spaces/get_node" \
    -H "Authorization: Bearer ${TENANT_ACCESS_TOKEN}" \
    --data-urlencode "token=${FEISHU_WIKI_TOKEN}" \
    --data-urlencode "obj_type=wiki"
)"

NODE_CODE="$(echo "$NODE_JSON" | jq -r '.code // empty')"
if [ "$NODE_CODE" != "0" ]; then
  echo "[error] failed to resolve wiki node:" >&2
  echo "$NODE_JSON" | jq . >&2
  exit 1
fi

TITLE="$(echo "$NODE_JSON" | jq -r '.data.node.title // ""')"
OBJ_TYPE="$(echo "$NODE_JSON" | jq -r '.data.node.obj_type // ""')"
OBJ_TOKEN="$(echo "$NODE_JSON" | jq -r '.data.node.obj_token // ""')"

echo "[info] title: ${TITLE}"
echo "[info] obj_type: ${OBJ_TYPE}"
echo "[info] obj_token: ${OBJ_TOKEN}"

if [ "$OBJ_TYPE" != "docx" ]; then
  echo "[error] this wiki node is not a docx document. obj_type=${OBJ_TYPE}" >&2
  exit 1
fi

if [ -z "$OBJ_TOKEN" ] || [ "$OBJ_TOKEN" = "null" ]; then
  echo "[error] empty obj_token returned" >&2
  exit 1
fi

echo "[3/3] Writing FEISHU_DOC_TOKEN back to env file..."

python3 - "$ENV_FILE" "$OBJ_TOKEN" <<'PY'
import sys
from pathlib import Path

env_path = Path(sys.argv[1])
obj_token = sys.argv[2]

lines = env_path.read_text().splitlines()
out = []
seen = False

for line in lines:
    if line.startswith("FEISHU_DOC_TOKEN="):
        out.append(f"FEISHU_DOC_TOKEN='{obj_token}'")
        seen = True
    else:
        out.append(line)

if not seen:
    out.append(f"FEISHU_DOC_TOKEN='{obj_token}'")

env_path.write_text("\n".join(out) + "\n")
PY

chmod 600 "$ENV_FILE"

echo "[ok] FEISHU_DOC_TOKEN updated in: $ENV_FILE"
echo "[ok] Use this token as the docx document token in Paper Radar."
