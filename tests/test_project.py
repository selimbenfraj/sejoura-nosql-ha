"""Standard library tests; exercises actual HTTP application and offline adapters."""
import datetime as dt, json, tempfile, threading, time, unittest, urllib.request, urllib.error, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from http.server import ThreadingHTTPServer
from app.server import handler_for
from app.service import Service, SESSION_TTL, CART_TTL, PROPERTY_TTL, AVAIL_TTL, hash_password,password_ok
from app.storage import DemoStore
from app.cache import MemoryCache

def day(n): return (dt.date.today()+dt.timedelta(days=n)).isoformat()

class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.sqlite"
        self.cache=MemoryCache(); self.db=DemoStore(self.path); self.service=Service(self.db,self.cache,"demo")
        self.server=ThreadingHTTPServer(("127.0.0.1",0),handler_for(self.service))
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.db.db.close();self.temp.cleanup()
    def req(self,path,method="GET",body=None,token=None,status=200):
        headers={"Accept":"application/json"}
        if token: headers["Authorization"]="Bearer "+token
        data=None
        if body is not None: headers["Content-Type"]="application/json";data=json.dumps(body).encode()
        q=urllib.request.Request(self.url+"/api"+path,data=data,headers=headers,method=method)
        try:
            with urllib.request.urlopen(q,timeout=10) as r: code=r.status;out=json.loads(r.read())
        except urllib.error.HTTPError as e: code=e.code;out=json.loads(e.read())
        self.assertEqual(code,status,out)
        return out
    def user(self,email="student@example.test"):
        return self.req("/auth/register","POST",{"name":"Demo Student","email":email,"phone":"+49 0000","password":"Secure!123"},status=201)["token"]
    def add(self,t,p="p01",a=2,b=5):
        return self.req("/cart","POST",{"property_id":p,"checkin":day(a),"checkout":day(b)},t,201)
    def checkout(self,t,rid=None):
        return self.req("/reservations","POST",{"request_id":rid or str(uuid.uuid4())},t,201)
    def test_account_security_profile(self):
        t=self.user()
        self.req("/profile",status=401)
        self.req("/auth/register","POST",{"name":"Other","email":"student@example.test","password":"Password123"},status=409)
        self.req("/auth/login","POST",{"email":"student@example.test","password":"bad"},status=401)
        p=self.req("/profile",token=t);self.assertNotIn("password_hash",p)
        self.req("/profile","PUT",{"name":"Updated Student","email":"updated@example.test","phone":"123"},t)
        self.req("/auth/login","POST",{"email":"student@example.test","password":"Secure!123"},status=401)
        self.req("/auth/login","POST",{"email":"updated@example.test","password":"Secure!123"})
        self.req("/auth/logout","POST",{},t)
        self.req("/profile",token=t,status=401)
    def test_search_quote_filter_dates(self):
        self.assertEqual(len(self.req("/properties")),6)
        result=self.req("/properties?country=Tunisie&rooms=3&min_price=100&max_price=120")
        self.assertEqual([x["property_id"] for x in result],["p04"])
        self.assertEqual(len(self.req("/properties?city=Berlin")),1)
        q=self.req("/properties/p01/quote?checkin="+day(2)+"&checkout="+day(5))
        self.assertEqual((q["nights"],q["service_cents"],q["total_cents"]),(3,1275,26775))
        self.req("/properties/p01/quote?checkin="+day(2)+"&checkout="+day(2),status=400)
        self.req("/properties?min_price=200&max_price=100",status=400)
    def test_cart_favorites_order_cancel(self):
        t=self.user();self.req("/favorites/p01","PUT",{},t)
        self.assertEqual(len(self.req("/favorites",token=t)),1)
        self.req("/favorites/p01","DELETE",token=t)
        self.assertEqual(self.req("/favorites",token=t),[])
        c=self.add(t);self.assertEqual(c["total_cents"],26775)
        self.req("/cart","POST",{"property_id":"p01","checkin":day(3),"checkout":day(4)},t,409)
        c=self.add(t,"p02");self.assertEqual(c["count"],2)
        c=self.req("/cart/"+c["items"][1]["item_id"],"DELETE",token=t);self.assertEqual(c["count"],1)
        rid=str(uuid.uuid4());o=self.checkout(t,rid);self.assertEqual(o["status"],"CONFIRMEE")
        self.assertEqual(self.checkout(t,rid)["reservation_id"],rid)
        self.assertEqual(self.req("/cart",token=t)["count"],0)
        self.assertEqual(self.req("/reservations",token=t)[0]["reservation_id"],rid)
        self.assertEqual(self.cache.pop()["reservation_id"],rid)
        self.assertFalse(self.req("/properties/p01/quote?checkin="+day(2)+"&checkout="+day(5))["available"])
        other=self.user("other@example.test")
        self.req("/reservations/"+rid+"/cancel","POST",{},other,404)
        self.req("/reservations/"+rid+"/cancel","POST",{},t)
        self.assertTrue(self.req("/properties/p01/quote?checkin="+day(2)+"&checkout="+day(5))["available"])
        self.assertEqual(self.req("/reservations",token=t)[0]["status"],"ANNULEE")
    def test_competing_orders_and_checkout_exclusion(self):
        a,b=self.user(),self.user("other@example.test")
        self.add(a);self.add(b)
        def confirm(t):
            q=urllib.request.Request(self.url+"/api/reservations",data=json.dumps({"request_id":str(uuid.uuid4())}).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+t},method="POST")
            try:
                with urllib.request.urlopen(q) as r:return r.status
            except urllib.error.HTTPError as e:return e.code
        with ThreadPoolExecutor(2) as pool: outcomes=sorted(pool.map(confirm,[a,b]))
        self.assertEqual(outcomes,[201,409])
        # Departure date isn't occupied; a new contiguous stay is valid.
        self.assertTrue(self.req("/properties/p01/quote?checkin="+day(5)+"&checkout="+day(7))["available"])
    def test_ttl_and_durable_history(self):
        t=self.user();self.add(t);o=self.checkout(t)
        self.assertEqual((SESSION_TTL,CART_TTL,PROPERTY_TTL,AVAIL_TTL),(1800,7200,300,60))
        self.cache.set("short",{"x":1},.02);time.sleep(.03);self.assertIsNone(self.cache.get("short"))
        self.cache.data.clear()
        self.req("/profile",token=t,status=401)
        t=self.req("/auth/login","POST",{"email":"student@example.test","password":"Secure!123"})["token"]
        self.assertEqual(self.req("/reservations",token=t)[0]["reservation_id"],o["reservation_id"])
        reopened=DemoStore(self.path)
        self.assertEqual(reopened.order(o["reservation_id"])["status"],"CONFIRMEE")
        reopened.db.close()
    def test_unknown_claim_outcome_recovery(self):
        t=self.user();self.add(t);rid=str(uuid.uuid4())
        original=self.db.claim
        def ambiguous(pid,days,rid):
            original(pid,days,rid)
            raise RuntimeError("Injected uncertain response")
        self.db.claim=ambiguous
        self.req("/reservations","POST",{"request_id":rid},t,503)
        self.assertEqual(self.db.order(rid)["status"],"EN_ATTENTE")
        self.db.claim=original
        self.req("/reservations","POST",{"request_id":rid},t,409)
        self.assertEqual(self.db.order(rid)["status"],"ANNULEE")
        self.assertTrue(self.db.available("p01",day(2),day(5)))
    def test_password_hash(self):
        h=hash_password("Secure!123"); self.assertTrue(password_ok("Secure!123",h)); self.assertFalse(password_ok("nope",h)); self.assertNotEqual(h,hash_password("Secure!123"))
    def test_real_claim_conflict_compensation_contract(self):
        t=self.user();self.add(t,"p01");self.add(t,"p02")
        original=self.db.claim
        def conflict(pid,days,rid):
            if pid=="p02":return False
            return original(pid,days,rid)
        self.db.claim=conflict;rid=str(uuid.uuid4())
        self.req("/reservations","POST",{"request_id":rid},t,409)
        self.assertEqual(self.db.order(rid)["status"],"ANNULEE")
        self.assertTrue(self.db.available("p01",day(2),day(5)))
        self.assertEqual(self.req("/cart",token=t)["count"],2)

    def test_auto_recover_interrupted_checkout(self):
        t=self.user();self.add(t);rid=str(uuid.uuid4())
        original=self.db.claim
        def ambiguous(pid,days,rid):
            original(pid,days,rid)
            raise RuntimeError("Injected disconnected Cassandra response")
        self.db.claim=ambiguous
        self.req("/reservations","POST",{"request_id":rid},t,503)
        self.assertTrue(self.db.has_job(rid))
        self.assertFalse(self.db.available("p01",day(2),day(5)))
        self.db.claim=original
        self.assertEqual(self.service.recover(age_seconds=0),1)
        self.assertEqual(self.db.order(rid)["status"],"ANNULEE")
        self.assertFalse(self.db.has_job(rid));self.assertTrue(self.db.available("p01",day(2),day(5)))

    def test_recover_confirmed_after_cache_failure_preserves_new_cart(self):
        from app.cache import CacheUnavailable
        t=self.user();self.add(t);rid=str(uuid.uuid4())
        original=self.cache.delete
        def broken(key):
            if key.startswith("cart:"): raise CacheUnavailable("Injected Redis outage")
            return original(key)
        self.cache.delete=broken
        o=self.checkout(t,rid);self.assertEqual(o["status"],"CONFIRMEE");self.assertTrue(self.db.has_job(rid))
        self.cache.delete=original
        self.add(t,"p02")
        self.assertEqual(self.service.recover(age_seconds=0),1)
        c=self.req("/cart",token=t);self.assertEqual(c["count"],1);self.assertEqual(c["items"][0]["property_id"],"p02")
        self.assertEqual(self.db.order(rid)["status"],"CONFIRMEE")
        self.assertEqual(self.cache.pop()["reservation_id"],rid)
        self.checkout(t,rid);self.assertIsNone(self.cache.pop())
        self.assertFalse(self.db.has_job(rid))

    def test_notification_publish_retry_is_deduplicated(self):
        t=self.user();self.add(t);rid=str(uuid.uuid4())
        original=self.db.unschedule
        def ambiguous(id): raise RuntimeError("Injected work-index write timeout")
        self.db.unschedule=ambiguous
        self.req("/reservations","POST",{"request_id":rid},t,503)
        self.assertEqual(self.db.order(rid)["status"],"CONFIRMEE")
        self.db.unschedule=original
        self.checkout(t,rid)
        self.assertEqual(self.cache.pop()["reservation_id"],rid)
        self.assertIsNone(self.cache.pop());self.assertFalse(self.db.has_job(rid))

    def test_recover_partial_cancellation(self):
        t=self.user();self.add(t);rid=str(uuid.uuid4());self.checkout(t,rid)
        original=self.db.release
        def interrupted(*args): raise RuntimeError("Injected cleanup failure")
        self.db.release=interrupted
        self.req("/reservations/"+rid+"/cancel","POST",{},t,503)
        self.assertEqual(self.db.order(rid)["status"],"ANNULEE");self.assertTrue(self.db.has_job(rid))
        self.db.release=original
        self.assertEqual(self.service.recover(age_seconds=0),1)
        self.assertTrue(self.db.available("p01",day(2),day(5)));self.assertFalse(self.db.has_job(rid))

    def test_checkout_reprices_from_storage_not_cache_or_client(self):
        p=self.db.property("p01");p["price_cents"]=100
        self.cache.set("property:p01",p,300)
        t=self.user();c=self.add(t);self.assertEqual(c["total_cents"],315)
        o=self.req("/reservations","POST",{"request_id":str(uuid.uuid4()),"total_cents":1},t,201)
        self.assertEqual(o["total_cents"],26775)

    def test_empty_work_job_recovery(self):
        rid=str(uuid.uuid4())
        from app.service import now
        self.db.schedule(rid,now())
        self.assertEqual(self.service.recover(age_seconds=0),1)
        self.assertFalse(self.db.has_job(rid))

    def test_health_assets_and_method_validation(self):
        h=self.req("/health");self.assertEqual(h["version"],"2.0.0")
        self.assertEqual(h["mode"],"demo");self.assertEqual(h["ttl"]["cart"],7200)
        for path in ("/","/app.js","/style.css","/img/p01.jpg"):
            with urllib.request.urlopen(self.url+path) as r:
                self.assertEqual(r.status,200);self.assertTrue(r.read())
        self.req("/properties/not-real",status=404)
        self.req("/auth/register","POST",{"name":"a","email":"bad","password":"1"},status=400)


if __name__=="__main__":unittest.main()
