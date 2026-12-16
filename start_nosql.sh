#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
profile=""
rf=1
if [ "${1:-}" = "ha" ]; then profile="-f compose.ha.yaml"; rf=3; fi
docker info >/dev/null
# shellcheck disable=SC2086
docker compose $profile up -d --build
url="http://127.0.0.1:${SEJOURA_PORT:-8080}"
echo "Waiting for NoSQL health: $url/api/health"
i=0
while [ "$i" -lt 150 ]; do
  if curl -fsS --max-time 6 "$url/api/health" 2>/dev/null | grep -Eq '"mode": "nosql".*"database_ok": true.*"cache_ok": true'; then
    echo "Ready: $url"
    echo "Verify: docker compose $profile exec -T app python ops/verify_nosql.py --expect-rf $rf"
    exit 0
  fi
  i=$((i+1)); sleep 5
done
# shellcheck disable=SC2086
docker compose $profile logs --tail=80 app
exit 1
