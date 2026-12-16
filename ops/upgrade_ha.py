"""In-place migration of an existing healthy Sejoura HA stack.
Run from the NEW source directory after backing up project files.
Never deletes/recreates Cassandra or any volume. Short maintenance outage.
"""
import os, sys, json, ipaddress
from ha_drill import Compose, Drill, REDIS, SENTINELS, STATIC_IPS, require

STATIC = STATIC_IPS

def fixed_network(c):
    return all(ip in c.ip_addresses(service) for service,ip in STATIC.items())


def ensure_api(c, d):
    try:
        return d.api()
    except Exception as exc:
        print(f"API unavailable: {exc}")
        c.cmd("up", "-d", "--no-deps", "--build",
              "--force-recreate", "app",
              timeout=1000, echo=True)
        return d.wait(
            "API healthy after application repair",
            d.api, timeout=900
        )

def main():
    os.environ.setdefault("SEJOURA_PORT","8085")
    c=Compose()
    c.execute(["docker","info","--format","{{.ServerVersion}}"],timeout=30)
    c.cmd("config","--quiet")
    d=Drill(c,wait_seconds=240)
    # Confirm the existing cluster before performing any maintenance.
    # Database checks must not depend on a running API.
    d.wait("three Cassandra UN",lambda:d.cassandra_status(3))
    cassandra_identity={s:c.start_identity(s) for s in ("cassandra1","cassandra2","cassandra3")}
    pair=d.wait("existing Redis synchronized with agreed primary",d.redis_pair)
    if fixed_network(c):
        endpoints=[c.exec(s,"redis-cli","-p","26379","--raw","SENTINEL","get-master-addr-by-name","sejoura").splitlines()[0] for s in SENTINELS]
        if all(endpoint==STATIC[pair["primary"]] for endpoint in endpoints):
            print("Static Redis addresses and numeric monitor already active. Run ops/ha_drill.py to verify.")
            ensure_api(c, d)
            return
    target=ipaddress.ip_network("172.30.50.0/24")
    ids=c.execute(["docker","network","ls","-q"]).splitlines()
    if ids:
        for network in json.loads(c.execute(["docker","network","inspect",*ids])):
            for cfg in network.get("IPAM",{}).get("Config",[]) or []:
                subnet=cfg.get("Subnet")
                if not subnet: continue
                other=ipaddress.ip_network(subnet,strict=False)
                if other.version==4 and other.overlaps(target):
                    require(network["Name"]=="sejoura-ha_redis-ha" and other==target,
                            f"Subnet overlap with {network['Name']}: {other}. Do not proceed until resolved.")
    print("Maintenance: application and Redis services will briefly stop; Cassandra remains running.",flush=True)
    # Offline migration assumes the old release used hostnames. Validate persisted
    # state before disruption; unknown numeric monitor addresses must not be guessed.
    for service in REDIS:
        require(c.exec(service,"redis-cli","CONFIG","REWRITE")=="OK",f"{service}: config rewrite failed")
    for service in SENTINELS:
        require(c.exec(service,"redis-cli","-p","26379","SENTINEL","FLUSHCONFIG")=="OK",f"{service}: flush failed")
        master=c.exec(service,"redis-cli","-p","26379","--raw","SENTINEL","get-master-addr-by-name","sejoura").splitlines()[0]
        require(master in REDIS or master in (STATIC[svc] for svc in REDIS),
                f"{service}: old numeric master {master}; inspect /data/sentinel.conf before migration.")
    follow=d.info(pair["replica"]).get("master_host","")
    require(follow in REDIS or follow in (STATIC[svc] for svc in REDIS),
            f"Replica has an unknown legacy numeric target {follow}; inspect /data/redis.conf before migration.")
    # Stop client writes before moving Redis. Stop Sentinels before data nodes
    # so they cannot elect a new primary during the intentional maintenance.
    c.cmd("stop","app",timeout=120,echo=True)
    c.cmd("stop",*SENTINELS,timeout=120,echo=True)
    c.cmd("stop",pair["replica"],pair["primary"],timeout=120,echo=True)
    c.cmd("up","-d","--no-deps","--force-recreate",*REDIS,timeout=600,echo=True)
    c.cmd("up","-d","--no-deps","--force-recreate",*SENTINELS,timeout=600,echo=True)
    d.wait("stable addresses active",lambda:fixed_network(c))
    d.wait("Redis synchronized with original primary",lambda:d.redis_pair(pair["primary"]))
    c.cmd("up","-d","--no-deps","--build","--force-recreate","app",timeout=1000,echo=True)
    d.wait("API healthy after migration",d.api,timeout=900)
    require(all(c.start_identity(s)==i for s,i in cassandra_identity.items()),"Cassandra identity changed unexpectedly")
    print("MIGRATION PASS: data volumes retained, Cassandra containers unchanged.")
    print("Now run: py -3 ops/ha_drill.py")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("MIGRATION FAILED:",e,file=sys.stderr)
        print("Do not delete volumes. Inspect docker compose -p sejoura-ha -f compose.ha.yaml ps -a and logs.",file=sys.stderr)
        raise SystemExit(1)
