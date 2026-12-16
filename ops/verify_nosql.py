"""Real Cassandra/Redis checks. Run INSIDE the app container after /api/health is healthy.
Usage: docker compose exec -T app python ops/verify_nosql.py --expect-rf 1
This never substitutes demo storage and performs only isolated fictitious test writes.
"""
import argparse, datetime as dt, json, sys, urllib.request, urllib.error, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.storage import CassandraStore,dates
from app.cache import RedisCache
p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8080")
p.add_argument("--expect-rf",type=int,choices=[1,3],required=True)
a=p.parse_args()
def req(path,method="GET",body=None,token=None,expect=200):
    headers={"Accept":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    enc=None
    if body is not None: headers["Content-Type"]="application/json";enc=json.dumps(body).encode()
    q=urllib.request.Request(a.url+"/api"+path,headers=headers,data=enc,method=method)
    try:
        with urllib.request.urlopen(q,timeout=40) as r: code=r.status;res=json.load(r)
    except urllib.error.HTTPError as e: code=e.code;res=json.load(e)
    assert code==expect,(path,code,res)
    return res
def signup():
    return req("/auth/register","POST",{"name":"NoSQL Verification","email":"check-"+uuid.uuid4().hex[:12]+"@example.test","password":"Verification123!","phone":""},expect=201)["token"]
def day(n):return (dt.date.today()+dt.timedelta(days=n)).isoformat()

h=req("/health")
assert h["mode"]=="nosql" and h["database_ok"] and h["cache_ok"] and h["replication_factor"]==a.expect_rf,h
print("PASS: real API health, mode nosql, RF="+str(a.expect_rf))
db=CassandraStore();cache=RedisCache()
tokens=[];orders=[]
try:
    table_names={r.table_name for r in db.session.execute("SELECT table_name FROM system_schema.tables WHERE keyspace_name='sejoura'")}
    expected={"users","users_by_email","properties","catalog_by_bucket","properties_by_country","properties_by_location","reservations","reservations_by_user","reservation_lines","availability_by_property","favorites_by_user","reservation_work"}
    assert expected<=table_names,expected-table_names
    meta=db.session.execute("SELECT replication FROM system_schema.keyspaces WHERE keyspace_name='sejoura'").one()
    assert int(meta.replication[db.dc])==a.expect_rf,meta
    print("PASS: 12 real Cassandra tables and NetworkTopologyStrategy replication")
    # Direct LWT competition bypasses the Service's local lock, so this exercises Cassandra Paxos.
    fake="verification-"+uuid.uuid4().hex
    ids=[str(uuid.uuid4()),str(uuid.uuid4())];nights=dates(day(10),day(12))
    try:
        with ThreadPoolExecutor(2) as pool:
            outcomes=list(pool.map(lambda rid:db.claim(fake,nights,rid),ids))
        assert sorted(outcomes)==[False,True],outcomes
        assert not db.available(fake,day(10),day(12))
        print("PASS: actual Cassandra conditional batch, concurrent claims, only one winner")
    finally:
        for rid in ids:db.release(fake,nights,rid)
    assert db.available(fake,day(10),day(12))
    # Exercise HTTP end to end and inspect the same real Redis keys.
    properties=req("/properties")
    assert len(properties)>=6
    pid=properties[0]["property_id"]
    req("/properties/"+pid)
    assert 0<cache.ttl("property:"+pid)<=300
    for i in range(3,330):
        start,end=day(i),day(i+2)
        q=req(f"/properties/{pid}/quote?checkin={start}&checkout={end}")
        if q["available"]:break
    else: raise AssertionError("No free dates")
    assert 0<cache.ttl(f"availability:{pid}:{start}:{end}")<=60
    token=signup();tokens.append(token)
    uid=req("/profile",token=token)["user_id"]
    assert 0<cache.ttl("session:"+token)<=1800
    payload={"property_id":pid,"checkin":start,"checkout":end}
    req("/favorites/"+pid,"PUT",{},token)
    assert pid in db.favorites(uid)
    req("/favorites/"+pid,"DELETE",token=token)
    req("/cart","POST",payload,token,201)
    assert 0<cache.ttl("cart:"+uid)<=7200
    print("PASS: Redis real property/availability/session/cart TTLs and Cassandra favorites")
    other=signup();tokens.append(other)
    req("/cart","POST",payload,other,201)
    rid=str(uuid.uuid4());orders.append((rid,token))
    o=req("/reservations","POST",{"request_id":rid},token,201)
    assert o["status"]=="CONFIRMEE" and o["total_cents"]==q["total_cents"] and db.order(rid)["status"]=="CONFIRMEE"
    assert cache.ttl("cart:"+uid)==-2
    assert req("/reservations","POST",{"request_id":rid},token,201)["reservation_id"]==rid
    req("/reservations","POST",{"request_id":str(uuid.uuid4())},other,409)
    assert not db.has_job(rid), "work index should be drained after successful publishing"
    print("PASS: Cassandra reservation and lines, actual Redis cart deletion, idempotency, conflict")
    req("/reservations/"+rid+"/cancel","POST",{},token)
    assert db.available(pid,start,end)
    print("PASS: cancellation releases actual Cassandra nights")
finally:
    for rid,token in orders:
        try:req("/reservations/"+rid+"/cancel","POST",{},token)
        except Exception as e:print("Cleanup needs review:",e)
    for token in tokens:
        try:req("/auth/logout","POST",{},token)
        except Exception:pass
    db.close()
print("REAL NOSQL VERIFICATION PASSED")
