"""Run real shell entrypoint file initialization using a stubbed Redis binary.
Does not start Redis. Verifies that persisted role/configuration is not overwritten.
"""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(shutil.which("sh"),"POSIX shell unavailable on this host")
class TestPersistentConfig(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.bin=self.root/"bin";self.bin.mkdir()
        stub=self.bin/"docker-entrypoint.sh"
        stub.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
        stub.chmod(0o755)
        cli=self.bin/"redis-cli";cli.write_text("#!/bin/sh\nexit 1\n");cli.chmod(0o755)
        self.env=dict(os.environ,PATH=str(self.bin)+os.pathsep+os.environ.get("PATH",""))
    def tearDown(self):self.temp.cleanup()
    def shell(self,script,env):
        return subprocess.run(["sh",str(ROOT/"ops"/script)],env=env,check=True,text=True,capture_output=True).stdout
    def test_replica_first_start_and_promotion_persisted(self):
        data=self.root/"redis"
        env=dict(self.env,REDIS_SERVICE_NAME="redis-replica",REDIS_INITIAL_ROLE="replica",SEJOURA_REDIS_DATA_DIR=str(data))
        self.shell("redis-ha-entrypoint.sh",env)
        cfg=data/"redis.conf";text=cfg.read_text()
        self.assertIn("replicaof 172.30.50.11 6379",text)
        self.assertIn("replica-announce-ip 172.30.50.12",text)
        # Model Sentinel CONFIG REWRITE after promotion, then restart entrypoint.
        promoted=text.replace("replicaof 172.30.50.11 6379","")
        cfg.write_text(promoted)
        self.shell("redis-ha-entrypoint.sh",env)
        self.assertEqual(cfg.read_text().split(),promoted.split())
    def test_legacy_config_migrates_without_role_reset(self):
        data=self.root/"legacy";data.mkdir()
        cfg=data/"sentinel.conf"
        cfg.write_text("port 26379\nsentinel resolve-hostnames yes\nsentinel monitor sejoura redis-replica 6379 2\nsentinel config-epoch sejoura 9\nsentinel known-sentinel sejoura sentinel3 26379 fake-id\nsentinel known-replica sejoura 172.19.0.2 6379\n")
        env=dict(self.env,SENTINEL_NAME="sentinel1",SEJOURA_SENTINEL_DATA_DIR=str(data))
        self.shell("sentinel-entrypoint.sh",env)
        value=cfg.read_text()
        self.assertIn("sentinel monitor sejoura 172.30.50.12 6379 2",value)
        self.assertIn("sentinel config-epoch sejoura 9",value)
        self.assertIn("sentinel known-sentinel sejoura 172.30.50.23",value)
        self.assertNotIn("172.19.0.2",value)
        self.assertIn("sentinel resolve-hostnames no",value)
        self.assertTrue((data/"sentinel.conf.pre-static").exists())
    def test_former_primary_rejoins_majority_selected_primary(self):
        data=self.root/"former"
        env=dict(self.env,REDIS_SERVICE_NAME="redis-master",REDIS_INITIAL_ROLE="primary",SEJOURA_REDIS_DATA_DIR=str(data))
        self.shell("redis-ha-entrypoint.sh",env)
        cli=self.bin/"redis-cli"
        cli.write_text("#!/bin/sh\nprintf '172.30.50.12\\n6379\\n'\n")
        self.shell("redis-ha-entrypoint.sh",env)
        self.assertIn("replicaof 172.30.50.12 6379",(data/"redis.conf").read_text())
    def test_unknown_monitor_fails_closed(self):
        data=self.root/"bad";data.mkdir()
        cfg=data/"sentinel.conf";original="sentinel monitor sejoura 172.19.0.7 6379 2\n"
        cfg.write_text(original)
        env=dict(self.env,SENTINEL_NAME="sentinel1",SEJOURA_SENTINEL_DATA_DIR=str(data))
        with self.assertRaises(subprocess.CalledProcessError): self.shell("sentinel-entrypoint.sh",env)
        self.assertEqual(cfg.read_text(),original)
    def test_sentinel_config_survives_elected_master_update(self):
        data=self.root/"sentinel"
        env=dict(self.env,SENTINEL_NAME="sentinel2",SEJOURA_SENTINEL_DATA_DIR=str(data),SEJOURA_SENTINEL_TEMPLATE=str(ROOT/"ops"/"sentinel.conf"))
        self.shell("sentinel-entrypoint.sh",env)
        cfg=data/"sentinel.conf";text=cfg.read_text()
        self.assertIn("sentinel announce-ip 172.30.50.22",text)
        elected=text.replace("sentinel monitor sejoura 172.30.50.11","sentinel monitor sejoura 172.30.50.12")
        cfg.write_text(elected)
        self.shell("sentinel-entrypoint.sh",env)
        self.assertEqual(cfg.read_text(),elected)
if __name__=="__main__":unittest.main()
