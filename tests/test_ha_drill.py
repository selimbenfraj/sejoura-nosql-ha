"""Simulated controller tests only. These prove failure handling, not actual failover."""
import json, tempfile, unittest
from pathlib import Path
from ops.ha_drill import Drill,parse_nodetool,parse_role,parse_sentinel_master

class FakeCompose:
    """Respond like Docker CLI tools. No real nodes or sockets exist in this test."""
    def __init__(self,primary="redis-master"):
        self.primary=primary;self.down=set();self.stops=[];self.starts=[]
        self.rf=3;self.fail_stop=None;self.fail_redis_smoke=False;self.fail_restore=None
        self.probe_checks=0;self.probe_cleaned=False
        self.addresses={"cassandra1":"172.18.0.2","cassandra2":"172.18.0.3","cassandra3":"172.18.0.4","redis-master":"172.30.50.11","redis-replica":"172.30.50.12","sentinel1":"172.30.50.21","sentinel2":"172.30.50.22","sentinel3":"172.30.50.23"}
    def execute(self,args,timeout=60,echo=False):return "test-version"
    def ip_addresses(self,service):return {self.addresses[service]}
    def start_identity(self,service):return "same-app stable-started-at"
    def cmd(self,*args,timeout=60,echo=False):
        if args[0]=="stop":
            svc=args[1];self.down.add(svc);self.stops.append(svc)
            if svc==self.primary:self.primary="redis-master" if svc=="redis-replica" else "redis-replica"
            if svc==self.fail_stop:raise RuntimeError("Simulated ambiguous stop response")
        elif args[0]=="start":
            svc=args[1];self.starts.append(svc)
            if svc==self.fail_restore:raise RuntimeError("Simulated failed restore")
            self.down.discard(svc)
        return ""
    def exec(self,service,*args,timeout=60,echo=False):
        if service in self.down:raise RuntimeError("Simulated stopped service")
        if args[:2]==("nodetool","status"):
            return "\n".join(f"{'DN' if s in self.down else 'UN'}  {ip}  123 KiB  16  100% uuid rack1" for s,ip in self.addresses.items() if s.startswith("cassandra"))
        if args[0]=="redis-cli" and "ROLE" in args:return "master\n0" if service==self.primary else f"slave\n{self.primary}\n6379\nconnected\n0"
        if args[0]=="redis-cli" and "INFO" in args and "sentinel" in args: return "sentinel_tilt:0"
        if args[0]=="redis-cli" and "INFO" in args:
            return f"role:slave\nmaster_host:{self.primary}\nmaster_link_status:up\nmaster_sync_in_progress:0\nslave_priority:100" if service!=self.primary else "role:master\nconnected_slaves:1"
        if "get-master-addr-by-name" in args:return self.primary+"\n6379"
        if "ckquorum" in args:
            n=3-sum(s.startswith("sentinel") for s in self.down)
            return f"OK {n} usable Sentinels. Quorum and failover authorization can be reached"
        if args[:2]==("python","-c"):
            return json.dumps({"mode":"nosql","replication_factor":self.rf,"consistency":"QUORUM","cache_topology":"Sentinel","database_ok":True,"cache_ok":True})
        if "ops/verify_nosql.py" in args:return "REAL NOSQL VERIFICATION PASSED"
        if "ops/smoke.py" in args:
            if self.fail_redis_smoke and any(s.startswith("redis-") for s in self.down):raise RuntimeError("Simulated smoke failure")
            return "SMOKE PASS: nosql"
        if "ops/ha_probe.py" in args:
            if "check" in args:self.probe_checks+=1
            if "cleanup" in args:self.probe_cleaned=True
            return "PASS probe (simulated)"
        raise AssertionError(args)

class FastDrill(Drill):
    def wait(self,label,predicate,timeout=None):
        value=predicate()
        if not value:raise RuntimeError("Mock predicate unavailable")
        return value

class TestDrill(unittest.TestCase):
    def run_drill(self,fake):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"test.json"
            result=FastDrill(fake,report=file).run()
            self.assertEqual(json.loads(file.read_text()),result)
            return result
    def test_parser(self):
        self.assertEqual(parse_nodetool("Datacenter: dc1\nUN  172.18.0.2  123 KiB\nDN  172.18.0.3  123 KiB"),{"172.18.0.2":"UN","172.18.0.3":"DN"})
        self.assertEqual(parse_role("master\n1"),"master")
        self.assertEqual(parse_sentinel_master("redis-replica\n6379"),"redis-replica")
        with self.assertRaises(RuntimeError):parse_sentinel_master("not an endpoint")
    def test_full_workflow_and_restore(self):
        c=FakeCompose();r=self.run_drill(c)
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(c.stops,["cassandra3","sentinel3","redis-master"])
        self.assertEqual(c.starts,c.stops);self.assertEqual(c.down,set())
        self.assertTrue(c.probe_cleaned);self.assertGreaterEqual(c.probe_checks,3)
        self.assertEqual(r["steps"][3]["detail"]["promoted"],"redis-replica")
    def test_detect_current_primary_not_static_name(self):
        c=FakeCompose("redis-replica");r=self.run_drill(c)
        self.assertEqual(r["status"],"PASS");self.assertEqual(c.stops[-1],"redis-replica")
        self.assertEqual(r["steps"][3]["detail"]["promoted"],"redis-master")
    def test_reject_wrong_replication_factor_before_fault(self):
        c=FakeCompose();c.rf=1;r=self.run_drill(c)
        self.assertEqual(r["status"],"FAIL");self.assertFalse(c.stops)
    def test_reject_old_network_before_fault(self):
        c=FakeCompose();c.addresses["redis-master"]="172.18.0.5";r=self.run_drill(c)
        self.assertEqual(r["status"],"FAIL");self.assertFalse(c.stops)
    def test_ambiguous_stop_restores(self):
        c=FakeCompose();c.fail_stop="cassandra3";r=self.run_drill(c)
        self.assertEqual(r["status"],"FAIL");self.assertIn("cassandra3",c.starts)
        self.assertFalse(c.down);self.assertTrue(c.probe_cleaned)
    def test_failed_redis_smoke_restores_primary_and_fails(self):
        c=FakeCompose();c.fail_redis_smoke=True;r=self.run_drill(c)
        self.assertEqual(r["status"],"FAIL");self.assertIn("redis-master",c.starts)
        self.assertFalse(c.down);self.assertTrue(c.probe_cleaned)
    def test_restore_failure_not_hidden(self):
        c=FakeCompose();c.fail_restore="cassandra3";r=self.run_drill(c)
        self.assertEqual(r["status"],"FAIL");self.assertIn("cassandra3",r["stopped_services_not_restored"])
        self.assertTrue(r["cleanup_errors"])
if __name__=="__main__":unittest.main()
