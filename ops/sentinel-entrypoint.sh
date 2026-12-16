#!/bin/sh
set -eu
: "${SENTINEL_NAME:?Missing Sentinel name}"
case "$SENTINEL_NAME" in sentinel1|sentinel2|sentinel3) ;; *) exit 1;; esac
. "$(dirname "$0")/ha-addresses.sh"
self="$(ha_ip "$SENTINEL_NAME")"
data_dir="${SEJOURA_SENTINEL_DATA_DIR:-/data}"
mkdir -p "$data_dir"
config="$data_dir/sentinel.conf"
if [ ! -f "$config" ]; then
  cp "${SEJOURA_SENTINEL_TEMPLATE:-/etc/sejoura/sentinel.conf}" "$config"
fi
# Preserve monitor, epoch and run ID. Replace only address representation.
ha_migrate "$config" sentinel "$self"
exec docker-entrypoint.sh redis-server "$config" --sentinel
