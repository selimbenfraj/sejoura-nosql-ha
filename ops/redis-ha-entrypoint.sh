#!/bin/sh
# A writable, per-node config allows Sentinel to persist REPLICAOF changes using CONFIG REWRITE.
set -eu
: "${REDIS_SERVICE_NAME:?Missing service name}"
: "${REDIS_INITIAL_ROLE:?Missing initial role}"
case "$REDIS_SERVICE_NAME" in redis-master|redis-replica) ;; *) echo "Invalid Redis service"; exit 1;; esac
case "$REDIS_INITIAL_ROLE" in primary|replica) ;; *) echo "Invalid Redis initial role"; exit 1;; esac
. "$(dirname "$0")/ha-addresses.sh"
self="$(ha_ip "$REDIS_SERVICE_NAME")"
data_dir="${SEJOURA_REDIS_DATA_DIR:-/data}"
mkdir -p "$data_dir"
config="$data_dir/redis.conf"
if [ ! -f "$config" ]; then
  cat > "$config" <<CONFIG
port 6379
bind 0.0.0.0
protected-mode no
dir $data_dir
appendonly yes
appendfsync everysec
replica-announce-ip $self
replica-announce-port 6379
CONFIG
  if [ "$REDIS_INITIAL_ROLE" = replica ]; then
    printf 'replicaof 172.30.50.11 6379\n' >> "$config"
  fi
fi
# A persisted role is preserved, including a previous successful promotion.
ha_migrate "$config" redis "$self"
# During a single-node return, use a majority of reachable Sentinels.
# This prevents the former primary starting in its stale role after failover.
# With no Sentinel quorum (cold cluster start), use the persisted local role.
votes_master=0; votes_replica=0
for sentinel in 172.30.50.21 172.30.50.22 172.30.50.23; do
  endpoint="$(timeout 2 redis-cli -h "$sentinel" -p 26379 --raw SENTINEL get-master-addr-by-name sejoura 2>/dev/null | sed -n '1p')" || endpoint=""
  case "$endpoint" in
    172.30.50.11) votes_master=$((votes_master+1));;
    172.30.50.12) votes_replica=$((votes_replica+1));;
  esac
done
target=""
if [ "$votes_master" -ge 2 ]; then target=172.30.50.11; fi
if [ "$votes_replica" -ge 2 ]; then target=172.30.50.12; fi
if [ -n "$target" ]; then
  # Only change the role when Sentinels agree; no manual promotion command.
  tmp="$config.role.$$"
  awk '$1!="replicaof" && $1!="slaveof"' "$config" > "$tmp"
  if [ "$self" != "$target" ]; then printf 'replicaof %s 6379\n' "$target" >> "$tmp"; fi
  mv "$tmp" "$config"
fi
exec docker-entrypoint.sh redis-server "$config"
