"""Run from project directory: python ops/smoke.py --expect nosql (or demo)."""
import argparse, datetime as dt, json, urllib.request, urllib.error, uuid
p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8080")
p.add_argument("--expect",choices=["nosql","demo"],default="nosql")
a=p.parse_args()
def req(path,method="GET",body=None,token=None,expect=200):
    h={"Accept":"application/json"}
    if token: h["Authorization"]="Bearer "+token
    b=None
    if body is not None: h["Content-Type"]="application/json";b=json.dumps(body).encode()
    r=urllib.request.Request(a.url+"/api"+path,headers=h,data=b,method=method)
    try:
        with urllib.request.urlopen(r,timeout=30) as f: code=f.status;res=json.load(f)
    except urllib.error.HTTPError as e: code=e.code;res=json.load(e)
    assert code==expect,(path,code,res)
    print(f"PASS {method:6} {path.split('?')[0]:42} {code}")
    return res
def signup():
    email="evaluation-"+uuid.uuid4().hex[:12]+"@example.test"
    return req("/auth/register","POST",{"name":"Evaluation Test","email":email,"phone":"","password":"DemoPass2026!"},expect=201)["token"]
health=req("/health")
assert health["mode"]==a.expect and health["database_ok"] and health["cache_ok"],health
props=req("/properties");assert len(props)>=1
p=props[0]["property_id"]
# Find a free future slot without disrupting pre-existing orders.
for i in range(3,330):
    checkin=(dt.date.today()+dt.timedelta(days=i)).isoformat()
    checkout=(dt.date.today()+dt.timedelta(days=i+2)).isoformat()
    q=req(f"/properties/{p}/quote?checkin={checkin}&checkout={checkout}")
    if q["available"]:break
else:raise AssertionError("Aucun créneau disponible")
t,u=signup(),signup()
req(f"/favorites/{p}","PUT",{},t)
assert req("/favorites",token=t)
req(f"/favorites/{p}","DELETE",token=t)
payload={"property_id":p,"checkin":checkin,"checkout":checkout}
req("/cart","POST",payload,t,201);req("/cart","POST",payload,u,201)
rid=str(uuid.uuid4())
try:
    order=req("/reservations","POST",{"request_id":rid},t,201)
    assert order["status"]=="CONFIRMEE" and order["total_cents"]==q["total_cents"]
    assert req("/cart",token=t)["count"]==0
    assert req("/reservations","POST",{"request_id":rid},t,201)["reservation_id"]==rid
    req("/reservations","POST",{"request_id":str(uuid.uuid4())},u,409)
    assert any(o["reservation_id"]==rid for o in req("/reservations",token=t))
finally:
    try:req(f"/reservations/{rid}/cancel","POST",{},t)
    except Exception as e:print("Cleanup needs review:",e)
req("/auth/logout","POST",{},t);req("/auth/logout","POST",{},u)
print("SMOKE PASS:",a.expect,health)
