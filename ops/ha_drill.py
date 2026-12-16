"""Host-side controlled failure drill for the *real* local HA Compose project.
Nothing is deleted. Only services belonging to sejoura-ha are stopped, one at a
time, and restarted in finally blocks. PASS requires actual Docker observations.
"""
import argparse, contextlib, datetime as dt, json, os, re, subprocess, sys, time, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CASSANDRA=("cassandra1","cassandra2","cassandra3")
REDIS=("redis-master","redis-replica")
SENTINELS=("sentinel1","sentinel2","sentinel3")
STATIC_IPS=dict(zip((*REDIS,*SENTINELS),("172.30.50.11","172.30.50.12","172.30.50.21","172.30.50.22","172.30.50.23")))

def require(condition,message):
    if not condition: raise RuntimeError(message)

def stamp(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def parse_nodetool(output):
    return {m.group(2):m.group(1) for m in re.finditer(r"^\s*([UD][NLJM])\s+(\S+)\s+",output,re.MULTILINE)}

def parse_role(output):
    first=output.strip().splitlines()
    if not first or first[0] not in ("master","slave"): raise RuntimeError("Redis ROLE did not return master/slave")
    return first[0]

def parse_sentinel_master(output):
    lines=output.strip().splitlines()
    require(len(lines)==2 and lines[0] and lines[1]=="6379","Unexpected Sentinel master endpoint")
    return lines[0]

def parse_info(output):
    return dict(line.split(":",1) for line in output.splitlines() if ":" in line and not line.startswith("#"))

class Compose:
    def __init__(self):
        self.prefix=["docker","compose","-p","sejoura-ha","-f",str(ROOT/"compose.ha.yaml")]
    def execute(self,args,timeout=60,echo=False):
        if echo: print("$ "+" ".join(args),flush=True)
        try:
            result=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        except FileNotFoundError as e: raise RuntimeError("Docker CLI not installed or not on PATH. Start Docker Desktop.") from e
        except subprocess.TimeoutExpired as e: raise RuntimeError("Command timed out: "+" ".join(args)) from e
        if result.returncode:
            raise RuntimeError("Command failed: "+" ".join(args)+"\n"+result.stdout[-3000:])
        if echo and result.stdout: print(result.stdout.strip(),flush=True)
        return result.stdout.strip()
    def cmd(self,*args,timeout=60,echo=False):
        return self.execute(self.prefix+list(args),timeout,echo)
    def exec(self,service,*args,timeout=60,echo=False):
        return self.cmd("exec","-T",service,*args,timeout=timeout,echo=echo)
    def container_id(self,service):
        result=self.cmd("ps","-q",service)
        require(len(result.splitlines())==1 and bool(result),f"No unique running container: {service}")
        return result
    def ip_addresses(self,service):
        cid=self.container_id(service)
        return set(self.execute(["docker","inspect","--format","{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}",cid]).split())
    def start_identity(self,service):
        cid=self.container_id(service)
        return cid+" "+self.execute(["docker","inspect","--format","{{.State.StartedAt}}",cid])

class Drill:
    def __init__(self,compose,start=False,wait_seconds=240,report=None):
        self.c=compose; self.start=start; self.wait_seconds=wait_seconds
        self.report=report
        self.run_id=str(uuid.uuid4());self.stopped=set();self.probe_started=False;self.identity=None
        self.events=[]
        self.started=stamp()
    def wait(self,label,predicate,timeout=None):
        deadline=time.monotonic()+(timeout if timeout is not None else self.wait_seconds)
        error=None; next_progress=time.monotonic()+15
        while True:
            try:
                result=predicate()
                if result:
                    print("READY:",label,flush=True)
                    return result
            except Exception as e: error=str(e)
            if time.monotonic()>=deadline:
                raise RuntimeError(f"Timed out waiting for {label}. Last error: {error or 'condition not met'}")
            if time.monotonic()>=next_progress:
                print(f"WAIT: {label}: {error or 'not ready'}",flush=True)
                next_progress=time.monotonic()+15
            time.sleep(3)
    def event(self,name,fn):
        started=time.monotonic()
        print("\n== "+name+" ==",flush=True)
        try:
            result=fn()
        except BaseException as e:
            self.events.append({"name":name,"status":"FAIL","seconds":round(time.monotonic()-started,2),"detail":str(e)})
            raise
        self.events.append({"name":name,"status":"PASS","seconds":round(time.monotonic()-started,2),"detail":result})
        print("PASS:",name,flush=True)
        return result
    def api(self):
        raw=self.c.exec("app","python","-c","import json,urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/api/health',timeout=10).read().decode())",timeout=18)
        h=json.loads(raw)
        require(h.get("mode")=="nosql" and h.get("replication_factor")==3 and h.get("consistency")=="QUORUM" and h.get("cache_topology")=="Sentinel" and h.get("database_ok") and h.get("cache_ok"),"Expected healthy real NoSQL RF=3 QUORUM / Sentinel stack")
        if self.identity: require(self.c.start_identity("app")==self.identity,"API container restarted during database failure")
        return h
    def cassandra_status(self,expected_up,victim_ips=None):
        raw=self.c.exec("cassandra1","nodetool","status",timeout=25)
        nodes=parse_nodetool(raw)
        require(len(nodes)==3,f"Expected exactly 3 Cassandra ring members, got {nodes}")
        require(sum(x=="UN" for x in nodes.values())==expected_up and sum(x=="DN" for x in nodes.values())==3-expected_up,f"Unexpected Cassandra ring state: {nodes}")
        if victim_ips: require(any(nodes.get(ip)=="DN" for ip in victim_ips),"Stopped Cassandra service not identified as DN")
        return nodes
    def role(self,service): return parse_role(self.c.exec(service,"redis-cli","--raw","ROLE",timeout=15))
    def info(self,service): return parse_info(self.c.exec(service,"redis-cli","--raw","INFO","replication",timeout=15))
    def endpoint_is(self,endpoint,service): return endpoint==service or endpoint in self.c.ip_addresses(service)
    def consensus(self,primary,sentinels=SENTINELS,expected_usable=None):
        observations={}
        for sentinel in sentinels:
            info=parse_info(self.c.exec(sentinel,"redis-cli","-p","26379","--raw","INFO","sentinel",timeout=15))
            require(info.get("sentinel_tilt")=="0",f"{sentinel} is in TILT mode or INFO is unavailable")
            out=self.c.exec(sentinel,"redis-cli","-p","26379","--raw","SENTINEL","get-master-addr-by-name","sejoura",timeout=15)
            endpoint=parse_sentinel_master(out)
            require(self.endpoint_is(endpoint,primary),f"{sentinel} points to {endpoint}, expected {primary}")
            quorum=self.c.exec(sentinel,"redis-cli","-p","26379","--raw","SENTINEL","ckquorum","sejoura",timeout=15)
            require(quorum.startswith("OK"),f"{sentinel} quorum not reachable: {quorum}")
            if expected_usable is not None:
                m=re.search(r"OK\s+(\d+) usable Sentinels",quorum)
                require(m and int(m.group(1))==expected_usable,f"{sentinel} has not observed {expected_usable} usable Sentinels: {quorum}")
            observations[sentinel]={"master":endpoint,"quorum":quorum,"tilt":0}
        return observations
    def redis_pair(self,expected_primary=None):
        roles={r:self.role(r) for r in REDIS}
        require(sorted(roles.values())==["master","slave"],f"Expected one Redis primary and replica, got {roles}")
        primary=next(s for s,r in roles.items() if r=="master")
        replica=next(s for s,r in roles.items() if r=="slave")
        if expected_primary: require(primary==expected_primary,f"Unexpected Redis primary {primary}")
        info=self.info(replica)
        require(int(info.get("slave_priority","0"))>0,"Replica is not eligible for promotion")
        require(info.get("master_link_status")=="up" and info.get("master_sync_in_progress")=="0","Replica has not finished synchronizing")
        require(self.endpoint_is(info.get("master_host",""),primary),"Replica does not follow active primary")
        require(int(self.info(primary).get("connected_slaves","0"))>=1,"Primary sees no connected replica")
        consensus=self.consensus(primary,expected_usable=3)
        return {"primary":primary,"replica":replica,"sentinels":consensus}
    def probe(self,action,*extra,echo=True):
        return self.c.exec("app","python","ops/ha_probe.py",action,"--run-id",self.run_id,*extra,timeout=150,echo=echo)
    def smoke(self):
        output=self.c.exec("app","python","ops/smoke.py","--expect","nosql",timeout=180,echo=True)
        require("SMOKE PASS: nosql" in output and "Cleanup needs review" not in output,"Real NoSQL smoke test or cleanup failed")
        self.api()
    @contextlib.contextmanager
    def outage(self,service):
        # Record intent before invoking Docker: even an ambiguous stop response triggers restore.
        self.stopped.add(service)
        try:
            self.c.cmd("stop",service,timeout=120,echo=True)
            yield
        finally:
            self.c.cmd("start",service,timeout=120,echo=True)
            self.stopped.discard(service)
    def baseline(self):
        self.c.execute(["docker","info","--format","{{.ServerVersion}}"],timeout=30)
        self.c.cmd("config","--quiet",timeout=30)
        if self.start:self.c.cmd("up","-d","--build",timeout=1500,echo=True)
        h=self.wait("API real RF=3",self.api,timeout=900 if self.start else self.wait_seconds)
        nodes=self.wait("3 Cassandra UN nodes",lambda:self.cassandra_status(3))
        for service,ip in STATIC_IPS.items():
            require(ip in self.c.ip_addresses(service),f"{service} missing dedicated address {ip}. Apply ops/upgrade_ha.py; do not rerun the old stack.")
        pair=self.wait("Redis primary, synchronized replica, three Sentinels",self.redis_pair)
        self.identity=self.c.start_identity("app")
        print("Cassandra:",nodes,flush=True)
        print("Redis:",pair["primary"],"primary,",pair["replica"],"replica",flush=True)
        # Baseline direct Cassandra LWT and Redis TTL validation.
        out=self.c.exec("app","python","ops/verify_nosql.py","--expect-rf","3",timeout=240,echo=True)
        require("REAL NOSQL VERIFICATION PASSED" in out,"Real NoSQL verification did not pass")
        self.probe_started=True
        self.probe("init")
        return {"api":h,"nodes":nodes,"redis":pair}
    def cassandra_outage(self):
        victim="cassandra3"
        ips=self.c.ip_addresses(victim)
        require(ips,"No Cassandra victim address")
        with self.outage(victim):
            nodes=self.wait("one Cassandra DN / two UN",lambda:self.cassandra_status(2,ips))
            self.wait("API health with Cassandra node stopped",self.api)
            self.probe("check")
            self.smoke()
        recovered=self.wait("three Cassandra UN after restart",lambda:self.cassandra_status(3))
        self.wait("API health after Cassandra rejoin",self.api)
        return {"stopped":victim,"during_outage":nodes,"after_restart":recovered,"read_and_write_smoke":"PASS"}
    def sentinel_outage(self):
        pair=self.wait("Redis fully synchronized",self.redis_pair)
        with self.outage("sentinel3"):
            remaining=self.wait("two remaining Sentinels agree",lambda:self.consensus(pair["primary"],SENTINELS[:2],expected_usable=2))
            self.wait("API healthy with one Sentinel stopped",self.api)
            self.probe("check")
        after=self.wait("three Sentinels agree",lambda:self.consensus(pair["primary"],expected_usable=3))
        return {"stopped":"sentinel3","remaining":remaining,"after_restart":after}
    def redis_outage(self):
        pair=self.wait("Redis ready for controlled failover",self.redis_pair)
        former,successor=pair["primary"],pair["replica"]
        # The specific session/cart must be on the actual replica *before* failure.
        self.wait("application session and cart synchronized to replica",lambda:self.probe("replica","--replica",successor,echo=False))
        started=time.monotonic()
        with self.outage(former):
            def promoted():
                require(self.role(successor)=="master","Replica not yet promoted")
                return self.consensus(successor)
            observations=self.wait("automatic Sentinel promotion",promoted)
            promotion=round(time.monotonic()-started,2)
            self.wait("API discovers promoted Redis master",self.api)
            available=round(time.monotonic()-started,2)
            self.probe("check")
            self.smoke()
        after=self.wait("former primary rejoins as synchronized replica",lambda:self.redis_pair(successor))
        self.wait("API healthy after Redis rejoin",self.api)
        self.probe("check")
        return {"stopped":former,"promoted":successor,"observed_promotion_seconds":promotion,"observed_api_recovery_seconds":available,"sentinels":observations,"after_restart":after,"read_and_write_smoke":"PASS","preexisting_session_and_cart":"PASS"}
    def run(self):
        error=None;cleanup_errors=[];diagnostics={}
        try:
            self.event("Baseline actual Cassandra RF=3 / Redis Sentinel and LWT / TTL / HTTP",self.baseline)
            self.event("Cassandra node outage, QUORUM reads/writes, rejoin",self.cassandra_outage)
            self.event("Single Sentinel outage and recovery",self.sentinel_outage)
            self.event("Automatic Redis primary failover, data continuity, writes and rejoin",self.redis_outage)
            self.event("Final healthy API and three Cassandra UN nodes",lambda:{"health":self.api(),"nodes":self.cassandra_status(3),"redis":self.redis_pair()})
        except BaseException as e:
            error=str(e) or type(e).__name__
            print("FAIL:",error,file=sys.stderr,flush=True)
            # Keep actual Sentinel logs and the last topology in the failure report.
            for label,args in (("sentinel_logs",("logs","--tail=100",*SENTINELS)),("containers",("ps","-a"))):
                try: diagnostics[label]=self.c.cmd(*args,timeout=30)
                except Exception as diagnostic_error: diagnostics[label]=str(diagnostic_error)
        finally:
            for service in sorted(self.stopped):
                try:
                    self.c.cmd("start",service,timeout=120,echo=True);self.stopped.discard(service)
                except Exception as e:cleanup_errors.append(f"Could not restore {service}: {e}")
            if self.probe_started:
                try:
                    self.identity=None  # cleanup is still attempted if an API restart already caused failure
                    self.wait("healthy API for cleanup",self.api,timeout=180)
                    self.probe("cleanup")
                except Exception as e:cleanup_errors.append(f"Probe cleanup failed: {e}")
        passed=error is None and not cleanup_errors and len(self.events)==5 and all(x["status"]=="PASS" for x in self.events)
        report={"schema":"sejoura-ha-validation-v1","run_id":self.run_id,"environment":"ACTUAL DOCKER COMPOSE sejoura-ha","started_utc":self.started,"finished_utc":stamp(),"status":"PASS" if passed else "FAIL","steps":self.events,"error":error,"cleanup_errors":cleanup_errors,"diagnostics":diagnostics,"stopped_services_not_restored":sorted(self.stopped)}
        if self.report:
            self.report.parent.mkdir(parents=True,exist_ok=True)
            pending=self.report.with_suffix(".tmp")
            pending.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
            pending.replace(self.report)
            markdown=self.report.with_suffix(".md")
            rows=["# Séjoura — HA validation evidence", "", "**Result: "+report["status"]+"**", "",
                  "Run: "+self.run_id,"Started (UTC): "+self.started,"Finished (UTC): "+report["finished_utc"],
                  "", "This report was generated by the Docker failover controller.", "", "| Test | Result | Duration |","|---|---|---:|"]
            for step in self.events:
                rows.append(f"| {step['name']} | {step['status']} | {step['seconds']} s |")
            if error: rows.extend(["","## Error",error])
            if diagnostics: rows.extend(["","## Diagnostics","```json",json.dumps(diagnostics,indent=2,ensure_ascii=False),"```"])
            if cleanup_errors: rows.extend(["","## Cleanup warnings",*cleanup_errors])
            for step in self.events:
                if step.get("detail") is not None:
                    rows.extend(["","## "+step["name"],"```json",json.dumps(step["detail"],indent=2,ensure_ascii=False),"```"])
            markdown.write_text("\n".join(rows)+"\n",encoding="utf-8")
            print("Evidence:",self.report,"and",markdown,flush=True)
        print("HA VALIDATION "+report["status"],flush=True)
        return report

def main():
    parser=argparse.ArgumentParser(description="Controlled HA test on the educational Docker cluster (stops/restores individual containers).")
    parser.add_argument("--start",action="store_true",help="Build and start the HA stack first")
    parser.add_argument("--wait-seconds",type=int,default=240)
    parser.add_argument("--report",type=Path,default=ROOT/"docs"/"ha_validation_result.json")
    args=parser.parse_args()
    require(args.wait_seconds>=10,"Wait timeout must be at least 10 seconds")
    status=Drill(Compose(),args.start,args.wait_seconds,args.report).run()["status"]
    raise SystemExit(0 if status=="PASS" else 1)
if __name__=="__main__":main()
