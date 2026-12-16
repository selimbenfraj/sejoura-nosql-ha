"""Storage contracts: SQLite demo and actual Cassandra CQL adapter."""
import os, json, sqlite3, threading, time, uuid, datetime as dt, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def uid(): return str(uuid.uuid4())
def dates(start,end):
    a,b=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    return [(a+dt.timedelta(days=i)).isoformat() for i in range((b-a).days)]
def clean(row):
    if row is None: return None
    result=row._asdict() if hasattr(row,"_asdict") else dict(row)
    for k,v in result.items():
        if isinstance(v,uuid.UUID): result[k]=str(v)
        elif isinstance(v,dt.datetime): result[k]=(v.replace(tzinfo=dt.timezone.utc) if v.tzinfo is None else v.astimezone(dt.timezone.utc)).isoformat(timespec="milliseconds").replace("+00:00","Z")
        elif type(v).__name__=="Date" or isinstance(v,dt.date): result[k]=str(v)
    return result
def as_uuid(s): return uuid.UUID(s)
def as_date(s): return dt.date.fromisoformat(s)
def catalog(): return json.loads((ROOT/"app/catalog.json").read_text(encoding="utf-8"))

def schema_statements(source):
    """Split the bundled simple DDL after removing its full-line CQL comments."""
    source="\n".join(line for line in source.lstrip("\ufeff").splitlines()
                     if not line.lstrip().startswith(("--","//")))
    return [stmt.strip() for stmt in source.split(";") if stmt.strip()]

def conditional_batch_applied(result):
    """Read the batch-level [applied] flag from all returned LWT rows.

    Cassandra can return multiple conflicting rows when a conditional batch
    fails. The driver's ResultSet.was_applied assumes exactly one row.
    """
    flags=[row[0] for row in result]
    if not flags or any(type(flag) is not bool for flag in flags) or any(flag != flags[0] for flag in flags):
        raise RuntimeError("Unexpected Cassandra conditional batch result")
    return flags[0]

class DemoStore:
    """SQLite stores persistent data only for an explicitly selected offline demo."""
    def __init__(self,path):
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.lock=threading.RLock()
        with self.db:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE,name TEXT,phone TEXT,password_hash TEXT);
            CREATE TABLE IF NOT EXISTS properties(id TEXT PRIMARY KEY,data TEXT);
            CREATE TABLE IF NOT EXISTS reservations(id TEXT PRIMARY KEY, user_id TEXT, created_at TEXT, status TEXT, data TEXT);
            CREATE INDEX IF NOT EXISTS history ON reservations(user_id,created_at DESC);
            CREATE TABLE IF NOT EXISTS reservation_lines(id TEXT PRIMARY KEY,reservation_id TEXT,data TEXT);
            CREATE TABLE IF NOT EXISTS availability(property_id TEXT,stay_date TEXT,reservation_id TEXT,PRIMARY KEY(property_id,stay_date));
            CREATE TABLE IF NOT EXISTS favorites(user_id TEXT,property_id TEXT,PRIMARY KEY(user_id,property_id));
            CREATE TABLE IF NOT EXISTS reservation_work(id TEXT PRIMARY KEY, created_at TEXT);
            """)
            for p in catalog(): self.db.execute("INSERT OR IGNORE INTO properties VALUES(?,?)",(p["property_id"],json.dumps(p)))
    def ping(self):
        with self.lock: return bool(self.db.execute("SELECT 1").fetchone())
    def close(self):
        with self.lock: self.db.close()
    def schedule(self,rid,created_at):
        with self.lock,self.db: self.db.execute("INSERT OR REPLACE INTO reservation_work VALUES(?,?)",(rid,created_at))
    def unschedule(self,rid):
        with self.lock,self.db: self.db.execute("DELETE FROM reservation_work WHERE id=?",(rid,))
    def has_job(self,rid):
        with self.lock: return bool(self.db.execute("SELECT 1 FROM reservation_work WHERE id=?",(rid,)).fetchone())
    def jobs(self):
        with self.lock: return [dict(r) for r in self.db.execute("SELECT id AS reservation_id,created_at FROM reservation_work")]
    def user(self,id):
        with self.lock:
            r=self.db.execute("SELECT id AS user_id,email,name,phone,password_hash FROM users WHERE id=?",(id,)).fetchone()
            return dict(r) if r else None
    def by_email(self,email):
        with self.lock:
            r=self.db.execute("SELECT id FROM users WHERE email=?",(email,)).fetchone()
            return self.user(r[0]) if r else None
    def create_user(self,u):
        with self.lock,self.db:
            try: self.db.execute("INSERT INTO users VALUES(?,?,?,?,?)",(u["user_id"],u["email"],u["name"],u["phone"],u["password_hash"])); return True
            except sqlite3.IntegrityError: return False
    def update_user(self,u,old):
        with self.lock,self.db:
            try: self.db.execute("UPDATE users SET email=?,name=?,phone=? WHERE id=?",(u["email"],u["name"],u["phone"],u["user_id"])); return True
            except sqlite3.IntegrityError: return False
    def property(self,pid):
        with self.lock:
            r=self.db.execute("SELECT data FROM properties WHERE id=?",(pid,)).fetchone()
            return json.loads(r[0]) if r else None
    def search(self,country,city,lo,hi):
        with self.lock:
            allp=[json.loads(r[0]) for r in self.db.execute("SELECT data FROM properties")]
        return sorted([p for p in allp if (not country or p["country"]==country) and (not city or p["city"]==city) and lo<=p["price_cents"]<=hi],key=lambda p:p["price_cents"])
    def available(self,pid,start,end):
        with self.lock:
            return not self.db.execute("SELECT 1 FROM availability WHERE property_id=? AND stay_date>=? AND stay_date<? LIMIT 1",(pid,start,end)).fetchone()
    def create_order(self,o,lines):
        with self.lock,self.db:
            self.db.execute("INSERT INTO reservations VALUES(?,?,?,?,?)",(o["reservation_id"],o["user_id"],o["created_at"],o["status"],json.dumps(o)))
            for l in lines: self.db.execute("INSERT INTO reservation_lines VALUES(?,?,?)",(l["line_id"],o["reservation_id"],json.dumps(l)))
    def claim(self,pid,days,rid):
        with self.lock:
            try:
                with self.db:
                    for date in days: self.db.execute("INSERT INTO availability VALUES(?,?,?)",(pid,date,rid))
                return True
            except sqlite3.IntegrityError: return False
    def release(self,pid,days,rid):
        with self.lock,self.db:
            for date in days: self.db.execute("DELETE FROM availability WHERE property_id=? AND stay_date=? AND reservation_id=?",(pid,date,rid))
    def status(self,rid,status):
        with self.lock,self.db: self.db.execute("UPDATE reservations SET status=? WHERE id=?",(status,rid))
    def order(self,rid):
        with self.lock:
            r=self.db.execute("SELECT status,data FROM reservations WHERE id=?",(rid,)).fetchone()
            if not r: return None
            return dict(json.loads(r["data"]),status=r["status"],lines=[json.loads(x[0]) for x in self.db.execute("SELECT data FROM reservation_lines WHERE reservation_id=?",(rid,))])
    def history(self,user):
        with self.lock:
            return [self.order(r[0]) for r in self.db.execute("SELECT id FROM reservations WHERE user_id=? ORDER BY created_at DESC",(user,))]
    def favorites(self,user):
        with self.lock: return [r[0] for r in self.db.execute("SELECT property_id FROM favorites WHERE user_id=?",(user,))]
    def favorite(self,user,pid,add):
        with self.lock,self.db:
            self.db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?)" if add else "DELETE FROM favorites WHERE user_id=? AND property_id=?",(user,pid))

class CassandraStore:
    def __init__(self):
        from cassandra.cluster import Cluster
        from cassandra import ConsistencyLevel
        from cassandra.query import SimpleStatement
        self.CL=ConsistencyLevel; self.Statement=SimpleStatement
        self.rf=int(os.getenv("CASSANDRA_RF","1"))
        if self.rf not in (1,3): raise ValueError("CASSANDRA_RF must be 1 or 3 for supplied profiles")
        self.level=self.CL.QUORUM if self.rf>1 else self.CL.ONE
        self.dc=os.getenv("CASSANDRA_DC","datacenter1")
        if not self.dc.replace("_","").isalnum(): raise ValueError("Invalid DC")
        hosts=[h.strip() for h in os.getenv("CASSANDRA_HOSTS","cassandra").split(",") if h.strip()]
        self.cluster=Cluster(hosts,connect_timeout=8)
        try:
            self.session=self.cluster.connect()
            replication="{'class':'NetworkTopologyStrategy','"+self.dc+"':"+str(self.rf)+"}"
            self.session.execute("CREATE KEYSPACE IF NOT EXISTS sejoura WITH replication="+replication)
            self.session.set_keyspace("sejoura")
            # Refuse silently running the HA configuration on an existing RF=1 keyspace.
            meta=self.session.execute("SELECT replication FROM system_schema.keyspaces WHERE keyspace_name='sejoura'").one()
            expected=int(meta.replication.get(self.dc,0)) if meta else 0
            if expected!=self.rf:
                # The v1 lightweight profile used SimpleStrategy/RF=1. Migrate that local profile safely.
                if self.rf==1 and meta and meta.replication.get("class","").endswith("SimpleStrategy") and meta.replication.get("replication_factor")=="1":
                    self.session.execute("ALTER KEYSPACE sejoura WITH replication="+replication)
                else:
                    raise RuntimeError("Unexpected keyspace replication; use the matching Compose project")
            for stmt in schema_statements((ROOT/"db/schema.cql").read_text(encoding="utf-8-sig")):
                self.session.execute(stmt)
            for p in catalog(): self.seed(p)
        except Exception:
            self.cluster.shutdown()
            raise
    def close(self): self.cluster.shutdown()
    @staticmethod
    def bucket(rid): return zlib.crc32(str(rid).encode())%8
    def schedule(self,rid,created_at):
        stamp=dt.datetime.fromisoformat(created_at.replace("Z","+00:00"))
        self.q("INSERT INTO reservation_work (bucket,reservation_id,created_at) VALUES (%s,%s,%s)",(self.bucket(rid),as_uuid(rid),stamp))
    def unschedule(self,rid):
        self.q("DELETE FROM reservation_work WHERE bucket=%s AND reservation_id=%s",(self.bucket(rid),as_uuid(rid)))
    def has_job(self,rid):
        return bool(self.q("SELECT reservation_id FROM reservation_work WHERE bucket=%s AND reservation_id=%s",(self.bucket(rid),as_uuid(rid))).one())
    def jobs(self):
        return [clean(row) for b in range(8) for row in self.q("SELECT reservation_id,created_at FROM reservation_work WHERE bucket=%s",(b,))]
    def q(self,cql,args=(),serial=False):
        stmt=self.Statement(cql,consistency_level=self.level,serial_consistency_level=self.CL.SERIAL if serial else None)
        return self.session.execute(stmt,args)
    def one(self,cql,args): return clean(self.q(cql,args).one())
    def ping(self): return bool(self.q("SELECT property_id FROM properties WHERE property_id=%s",("p01",)).one())
    def seed(self,p):
        pid=p["property_id"]; price=p["price_cents"]
        self.q("INSERT INTO properties (property_id,title,description,city,country,price_cents,rooms,guests,amenities,images) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",tuple(p[k] for k in ("property_id","title","description","city","country","price_cents","rooms","guests","amenities","images")))
        self.q("INSERT INTO catalog_by_bucket (bucket,price_cents,property_id) VALUES (%s,%s,%s)",(zlib.crc32(pid.encode())%8,price,pid))
        self.q("INSERT INTO properties_by_country (country,price_cents,property_id) VALUES (%s,%s,%s)",(p["country"],price,pid))
        self.q("INSERT INTO properties_by_location (country,city,price_cents,property_id) VALUES (%s,%s,%s,%s)",(p["country"],p["city"],price,pid))
    def user(self,id): return self.one("SELECT * FROM users WHERE user_id=%s",(as_uuid(id),))
    def by_email(self,email):
        r=self.one("SELECT * FROM users_by_email WHERE email=%s",(email,))
        u=self.user(r["user_id"]) if r else None
        return u if u and u["email"]==email else None
    def claim_email(self,email,id):
        """Own an email via LWT. A stale alias may be repaired by the single API instance."""
        r=self.q("INSERT INTO users_by_email (email,user_id) VALUES (%s,%s) IF NOT EXISTS",(email,id),True)
        if r.was_applied: return True
        owner=self.one("SELECT user_id FROM users_by_email WHERE email=%s",(email,))
        if not owner: return False
        if owner["user_id"]==str(id): return True
        existing=self.user(owner["user_id"])
        if existing and existing["email"]!=email:
            # Alias left by an interrupted profile update. Remove only its original owner.
            deleted=self.q("DELETE FROM users_by_email WHERE email=%s IF user_id=%s",(email,as_uuid(owner["user_id"])),True)
            if deleted.was_applied:
                return self.q("INSERT INTO users_by_email (email,user_id) VALUES (%s,%s) IF NOT EXISTS",(email,id),True).was_applied
        return False
    def create_user(self,u):
        # Write the durable user before claiming the email. An uncertain claim cannot create
        # an email pointer to a nonexistent user. A duplicate leaves no accessible account.
        id=as_uuid(u["user_id"])
        self.q("INSERT INTO users (user_id,email,name,phone,password_hash) VALUES (%s,%s,%s,%s,%s)",(id,u["email"],u["name"],u["phone"],u["password_hash"]))
        if not self.claim_email(u["email"],id):
            self.q("DELETE FROM users WHERE user_id=%s",(id,))
            return False
        return True
    def update_user(self,u,old):
        id=as_uuid(u["user_id"])
        if u["email"]!=old and not self.claim_email(u["email"],id): return False
        self.q("UPDATE users SET email=%s,name=%s,phone=%s WHERE user_id=%s",(u["email"],u["name"],u["phone"],id))
        if u["email"]!=old: self.q("DELETE FROM users_by_email WHERE email=%s IF user_id=%s",(old,id),True)
        return True
    def property(self,pid): return self.one("SELECT * FROM properties WHERE property_id=%s",(pid,))
    def search(self,country,city,lo,hi):
        suffix=" AND price_cents>=%s AND price_cents<=%s"
        if country and city: rows=self.q("SELECT property_id FROM properties_by_location WHERE country=%s AND city=%s"+suffix,(country,city,lo,hi))
        elif country: rows=self.q("SELECT property_id FROM properties_by_country WHERE country=%s"+suffix,(country,lo,hi))
        else:
            rows=[r for b in range(8) for r in self.q("SELECT property_id FROM catalog_by_bucket WHERE bucket=%s"+suffix,(b,lo,hi))]
        data=[self.property(r.property_id) for r in rows]
        return sorted([p for p in data if p and (not city or p["city"]==city)],key=lambda p:p["price_cents"])
    def available(self,pid,start,end):
        return not self.q("SELECT stay_date FROM availability_by_property WHERE property_id=%s AND stay_date>=%s AND stay_date<%s LIMIT 1",(pid,as_date(start),as_date(end))).one()
    def create_order(self,o,lines):
        from cassandra.query import BatchStatement
        rid,usr=as_uuid(o["reservation_id"]),as_uuid(o["user_id"])
        stamp=dt.datetime.fromisoformat(o["created_at"].replace("Z","+00:00"))
        batch=BatchStatement(consistency_level=self.level)
        batch.add("INSERT INTO reservations (reservation_id,user_id,created_at,status,total_cents,checkin,checkout) VALUES (%s,%s,%s,%s,%s,%s,%s)",(rid,usr,stamp,o["status"],o["total_cents"],as_date(o["checkin"]),as_date(o["checkout"])))
        batch.add("INSERT INTO reservations_by_user (user_id,created_at,reservation_id) VALUES (%s,%s,%s)",(usr,stamp,rid))
        for l in lines:
            batch.add("INSERT INTO reservation_lines (reservation_id,line_id,property_id,title,checkin,checkout,nightly_cents,nights,service_cents,total_cents) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(rid,as_uuid(l["line_id"]),l["property_id"],l["title"],as_date(l["checkin"]),as_date(l["checkout"]),l["nightly_cents"],l["nights"],l["service_cents"],l["total_cents"]))
        self.session.execute(batch)
    def claim(self,pid,days,rid):
        # Conditional batch: all rows in the same property partition.
        query="BEGIN BATCH "+" ".join("INSERT INTO availability_by_property (property_id,stay_date,reservation_id) VALUES (%s,%s,%s) IF NOT EXISTS;" for _ in days)+" APPLY BATCH"
        args=tuple(v for d in days for v in (pid,as_date(d),as_uuid(rid)))
        return conditional_batch_applied(self.q(query,args,True))
    def release(self,pid,days,rid):
        for d in days: self.q("DELETE FROM availability_by_property WHERE property_id=%s AND stay_date=%s IF reservation_id=%s",(pid,as_date(d),as_uuid(rid)),True)
    def status(self,rid,status): self.q("UPDATE reservations SET status=%s WHERE reservation_id=%s",(status,as_uuid(rid)))
    def order(self,rid):
        o=self.one("SELECT * FROM reservations WHERE reservation_id=%s",(as_uuid(rid),))
        if o: o["lines"]=[clean(r) for r in self.q("SELECT * FROM reservation_lines WHERE reservation_id=%s",(as_uuid(rid),))]
        return o
    def history(self,user):
        return [o for r in self.q("SELECT reservation_id FROM reservations_by_user WHERE user_id=%s",(as_uuid(user),)) if (o:=self.order(str(r.reservation_id)))]
    def favorites(self,user): return [r.property_id for r in self.q("SELECT property_id FROM favorites_by_user WHERE user_id=%s",(as_uuid(user),))]
    def favorite(self,user,pid,add):
        self.q("INSERT INTO favorites_by_user (user_id,property_id) VALUES (%s,%s)" if add else "DELETE FROM favorites_by_user WHERE user_id=%s AND property_id=%s",(as_uuid(user),pid))
