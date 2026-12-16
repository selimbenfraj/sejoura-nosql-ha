#!/bin/sh
# Dedicated network; no name lookups inside the Sentinel event loop.
ha_ip() {
  case "$1" in
    redis-master|172.30.50.11) echo 172.30.50.11 ;;
    redis-replica|172.30.50.12) echo 172.30.50.12 ;;
    sentinel1|172.30.50.21) echo 172.30.50.21 ;;
    sentinel2|172.30.50.22) echo 172.30.50.22 ;;
    sentinel3|172.30.50.23) echo 172.30.50.23 ;;
    *) return 1 ;;
  esac
}
# Convert the original hostname-based persisted configs in place.
# Unknown monitor/replication targets are unsafe: fail rather than guess.
# Stale *discovered* peers can safely be rediscovered by Sentinel.
ha_migrate() {
  cfg="$1"; kind="$2"; self="$3"
  tmp="$cfg.static.$$"
  if ! awk -v kind="$kind" -v self="$self" '
    function ip(a) {
      gsub(/"/,"",a)
      if(a=="redis-master" || a=="172.30.50.11") return "172.30.50.11"
      if(a=="redis-replica" || a=="172.30.50.12") return "172.30.50.12"
      if(a=="sentinel1" || a=="172.30.50.21") return "172.30.50.21"
      if(a=="sentinel2" || a=="172.30.50.22") return "172.30.50.22"
      if(a=="sentinel3" || a=="172.30.50.23") return "172.30.50.23"
      return ""
    }
    kind=="redis" && ($1=="replicaof" || $1=="slaveof") {
      a=ip($2); if(a=="" || a==self || (a!="172.30.50.11" && a!="172.30.50.12")) {bad=1; next}
      $2=a; print; next
    }
    kind=="redis" && ($1=="replica-announce-ip" || $1=="replica-announce-port") {next}
    kind=="sentinel" && $1=="sentinel" {
      if($2=="resolve-hostnames" || $2=="announce-hostnames" || $2=="announce-ip" || $2=="announce-port") next
      if($2=="monitor") {
        a=ip($4); if(a!="172.30.50.11" && a!="172.30.50.12") {bad=1; next}
        $4=a; monitor++; print; next
      }
      if($2=="known-replica" || $2=="known-slave" || $2=="known-sentinel") {
        a=ip($4); if(a=="") next
        $4=a; print; next
      }
    }
    {print}
    END {
      if(bad || (kind=="sentinel" && monitor!=1)) exit 42
      if(kind=="redis") {print "replica-announce-ip " self; print "replica-announce-port 6379"}
      else {print "sentinel resolve-hostnames no"; print "sentinel announce-hostnames no"; print "sentinel announce-ip " self; print "sentinel announce-port 26379"}
    }' "$cfg" > "$tmp"; then
    rm -f "$tmp"
    echo "Unsafe persisted endpoint in $cfg; keep volumes and inspect configuration before migration." >&2
    return 1
  fi
  if ! cmp -s "$cfg" "$tmp"; then
    [ -f "$cfg.pre-static" ] || cp -p "$cfg" "$cfg.pre-static"
    mv "$tmp" "$cfg"
  else rm -f "$tmp"; fi
}
