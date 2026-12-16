"""Internal real HA continuity probe; run via docker compose exec -T app.
Uses a single fictitious account, confirmed reservation, favourite and cart. State is
private in the app container and never printed. This is intentionally not a demo test.
"""
import argparse, datetime as dt, json, os, sys, tempfile, urllib.request, urllib.error, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

BASE="http://127.0.0.1:8080/api"
PASSWORD="SejouraHAProbe!2026"

def require(condition,message):
    if not condition: raise RuntimeError(message)

def request(route,method="GET",body=None,token=None,expect=200):
    headers={"Accept":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    data=None
    if body is not None:
        headers["Content-Type"]="application/json"
        data=json.dumps(body).encode()
    req=urllib.request.Request(BASE+route,method=method,headers=headers,data=data)
    try:
        with urllib.request.urlopen(req,timeout=30) as res: status=res.status;value=json.load(res)
    except urllib.error.HTTPError as e: status=e.code;value=json.load(e)
    require(status==expect,f"{method} {route}: status {status}, expected {expect}")
    return value

def health():
    value=request("/health")
    require(value.get("mode")=="nosql" and value.get("replication_factor")==3 and
            value.get("consistency")=="QUORUM" and value.get("cache_topology")=="Sentinel" and
            value.get("database_ok") and value.get("cache_ok"),"Actual RF=3/Sentinel/QUORUM API is not healthy")
    return value

def day(n): return (dt.date.today()+dt.timedelta(days=n)).isoformat()

def free_slot(props,skip=None):
    for prop in props:
        pid=prop["property_id"]
        for n in range(7,300,3):
            start,end=day(n),day(n+2)
            if skip==(pid,start,end): continue
            q=request(f"/properties/{pid}/quote?checkin={start}&checkout={end}")
            if q.get("available"):
                return {"property_id":pid,"checkin":start,"checkout":end}
    raise RuntimeError("No free dates for isolated probe")

def path_for(run_id):
    return Path(tempfile.gettempdir())/("sejoura-ha-"+str(uuid.UUID(run_id))+".json")

def save(path,state):
    temp=path.with_suffix(".tmp")
    with open(temp,"w",encoding="utf-8") as f: json.dump(state,f)
    try: os.chmod(temp,0o600)
    except OSError: pass
    os.replace(temp,path)

def init(path,run_id):
    health()
    email="ha-"+uuid.UUID(run_id).hex+"@example.test"
    state={"email":email,"reservation_id":None}
    save(path,state)
    auth=request("/auth/register","POST",{"name":"HA Probe","email":email,"password":PASSWORD,"phone":""},expect=201)
    state["token"]=auth["token"]
    state["user_id"]=auth["user"]["user_id"]
    save(path,state)
    t=state["token"]
    props=request("/properties")
    require(bool(props),"Catalog is empty")
    booking=free_slot(props)
    state["booking"]=booking
    state["reservation_id"]=str(uuid.uuid4())
    save(path,state)
    request("/cart","POST",booking,t,201)
    o=request("/reservations","POST",{"request_id":state["reservation_id"]},t,201)
    require(o["status"]=="CONFIRMEE","Initial reservation was not confirmed")
    state["total_cents"]=o["total_cents"]
    save(path,state)
    request("/favorites/"+booking["property_id"],"PUT",{},t)
    state["favorite"]=booking["property_id"]
    save(path,state)
    cart=free_slot(props)
    c=request("/cart","POST",cart,t,201)
    require(c["count"]==1,"Expected one separate cart item")
    state["item_id"]=c["items"][0]["item_id"]
    save(path,state)
    check(state)
    print("PASS: baseline persistent reservation + favorite, replicated-state candidate session + cart")

def check(state):
    health()
    t=state["token"]
    profile=request("/profile",token=t)
    require(profile["user_id"]==state["user_id"],"Original session/user did not survive")
    history=request("/reservations",token=t)
    order=next((x for x in history if x["reservation_id"]==state["reservation_id"]),None)
    require(order and order["status"]=="CONFIRMEE" and order["total_cents"]==state["total_cents"],"Persistent confirmed reservation lost or altered")
    require(any(x["property_id"]==state["favorite"] for x in request("/favorites",token=t)),"Persistent favorite lost")
    cart=request("/cart",token=t)
    require(any(x["item_id"]==state["item_id"] for x in cart["items"]),"Original cart item lost")
    b=state["booking"]
    q=request(f"/properties/{b['property_id']}/quote?checkin={b['checkin']}&checkout={b['checkout']}")
    require(not q["available"],"Previously reserved nights became available")
    print("PASS: same session, persistent reservation/favorite, original cart, occupied dates")

def replica(state,service):
    # Read directly on the live replica, before the outage; don't merely assume replication.
    from redis import Redis
    client=Redis(host=service,port=6379,socket_timeout=3,decode_responses=True)
    rep=client.info("replication")
    require(rep.get("role")=="slave" and rep.get("master_link_status")=="up" and not rep.get("master_sync_in_progress"),"Replica has not synchronized")
    session=client.get("session:"+state["token"])
    cart=client.get("cart:"+state["user_id"])
    require(session and json.loads(session)["user_id"]==state["user_id"],"Original session has not reached replica")
    require(cart and any(x["item_id"]==state["item_id"] for x in json.loads(cart)),"Original cart has not reached replica")
    require(client.ttl("session:"+state["token"])>0 and client.ttl("cart:"+state["user_id"])>0,"Replica TTLs missing")
    print("PASS: original session and cart are present with TTL on the synchronized replica")

def cleanup(path,state):
    if not state.get("token"):
        # Account creation could have committed before response loss.
        try:
            auth=request("/auth/login","POST",{"email":state["email"],"password":PASSWORD})
        except Exception:
            # No confirmed order could exist before cart/account setup.
            path.unlink(missing_ok=True)
            print("No reservation to clean up")
            return
        state["token"]=auth["token"]
    t=state["token"]
    try: request("/profile",token=t)
    except Exception:
        t=request("/auth/login","POST",{"email":state["email"],"password":PASSWORD})["token"]
    if state.get("reservation_id"):
        history=request("/reservations",token=t)
        if any(o["reservation_id"]==state["reservation_id"] for o in history):
            request("/reservations/"+state["reservation_id"]+"/cancel","POST",{},t)
    if state.get("favorite"): request("/favorites/"+state["favorite"],"DELETE",token=t)
    if state.get("item_id"): request("/cart/"+state["item_id"],"DELETE",token=t)
    request("/auth/logout","POST",{},t)
    path.unlink(missing_ok=True)
    print("PASS: isolated probe booking canceled and temporary session/cart cleaned up")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["init","check","replica","cleanup"])
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--replica",choices=["redis-master","redis-replica"])
    args=parser.parse_args()
    path=path_for(args.run_id)
    if args.action=="init": init(path,args.run_id); return
    if args.action=="cleanup" and not path.exists(): return
    state=json.loads(path.read_text())
    if args.action=="check": check(state)
    elif args.action=="replica":
        if not args.replica: parser.error("--replica required")
        replica(state,args.replica)
    else: cleanup(path,state)
if __name__=="__main__": main()
