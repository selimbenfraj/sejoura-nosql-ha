"""HTTP / JSON API, same-origin static UI, local demo and real NoSQL modes."""
import argparse, datetime as dt, json, logging, os, re, threading, time, mimetypes
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs,unquote
from .cache import RedisCache,MemoryCache,CacheUnavailable
from .storage import DemoStore,CassandraStore
from .service import Service,ApiError,fail

STATIC=Path(__file__).parent/"static"
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
def make_service(mode,path):
    if mode=="demo": return Service(DemoStore(path),MemoryCache(),"demo")
    attempts=int(os.getenv("STARTUP_ATTEMPTS","90"))
    for attempt in range(attempts):
        db=None
        try:
            # Check Redis before creating a Cassandra cluster; close any failed connection.
            cache=RedisCache(); cache.ping()
            db=CassandraStore()
            return Service(db,cache,"nosql")
        except Exception as e:
            if db is not None: db.close()
            logging.warning("Attente des bases (%s/%s): %s",attempt+1,attempts,e)
            if attempt+1<attempts: time.sleep(5)
    raise RuntimeError("Cassandra/Redis non disponibles. Vérifiez les logs Docker.")


def handler_for(s):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args): logging.info(fmt,*args)
        def json(self,status,data):
            raw=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Cache-Control","no-store"); self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def body(self):
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<=length<=64000: fail(413,"Requête trop volumineuse.")
                data=json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data,dict): fail(400,"Objet JSON attendu.")
                return data
            except (ValueError,UnicodeDecodeError): fail(400,"JSON invalide.")
        def static(self,path):
            asset=(STATIC/("index.html" if path=="/" else unquote(path.lstrip("/")))).resolve()
            if not asset.is_relative_to(STATIC.resolve()) or not asset.is_file(): self.send_error(404); return
            raw=asset.read_bytes()
            self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(asset)[0] or "application/octet-stream"); self.send_header("Content-Length",str(len(raw))); self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; script-src 'self'; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(raw)
        def dispatch(self):
            p=urlparse(self.path); path=p.path; method=self.command; query={k:v[-1] for k,v in parse_qs(p.query).items()}
            try:
                if not path.startswith("/api/"):
                    if method=="GET": self.static(path); return
                    fail(404,"Route inconnue.")
                auth=self.headers.get("Authorization","")
                token=auth[7:].strip() if auth.startswith("Bearer ") else ""
                body=self.body() if method in ("POST","PUT","PATCH") else {}
                if path=="/api/health" and method=="GET":
                    try: cache=bool(s.cache.ping())
                    except CacheUnavailable: cache=False
                    try: db=bool(s.db.ping())
                    except Exception: db=False
                    return self.json(200 if db and cache else 503,{"version":"2.0.0","mode":s.mode,"database":("Cassandra" if s.mode=="nosql" else "SQLite (demo)"),"cache":("Redis" if s.mode=="nosql" else "Mémoire (demo)"),"database_ok":db,"cache_ok":cache,"replication_factor":getattr(s.db,"rf",None),"consistency":("QUORUM" if getattr(s.db,"rf",0)>1 else "ONE") if s.mode=="nosql" else None,"cache_topology":("Sentinel" if os.getenv("REDIS_SENTINELS") else "Standalone") if s.mode=="nosql" else "In-process","ttl":{"session":1800,"cart":7200,"property":300,"availability":60}})
                if path=="/api/properties" and method=="GET": return self.json(200,s.search(query))
                m=re.fullmatch(r"/api/properties/([\w-]+)(/quote)?",path)
                if m and method=="GET":
                    pid=m[1]
                    if m[2]:
                        q=s.quote(pid,query.get("checkin"),query.get("checkout"))
                        return self.json(200,dict(q,available=s.available(pid,q["checkin"],q["checkout"])))
                    return self.json(200,s.property(pid))
                if path=="/api/auth/register" and method=="POST": return self.json(201,s.signup(body))
                if path=="/api/auth/login" and method=="POST": return self.json(200,s.login(body))
                u=s.auth(token)
                if path=="/api/auth/logout" and method=="POST":
                    s.cache.delete("session:"+token); return self.json(200,{"ok":True})
                if path=="/api/profile":
                    if method=="GET": return self.json(200,s.profile(u))
                    if method=="PUT": return self.json(200,s.update_profile(u,token,body))
                if path=="/api/cart":
                    if method=="GET": return self.json(200,s.cart(u))
                    if method=="POST": return self.json(201,s.add_cart(u,body))
                m=re.fullmatch(r"/api/cart/([\w-]+)",path)
                if m and method=="DELETE": return self.json(200,s.remove_cart(u,m[1]))
                if path=="/api/favorites" and method=="GET": return self.json(200,s.favorites(u))
                m=re.fullmatch(r"/api/favorites/([\w-]+)",path)
                if m and method in ("PUT","DELETE"): return self.json(200,s.favorite(u,m[1],method=="PUT"))
                if path=="/api/reservations":
                    if method=="GET": return self.json(200,s.history(u))
                    if method=="POST": return self.json(201,s.checkout(u,body))
                m=re.fullmatch(r"/api/reservations/([\w-]+)/cancel",path)
                if m and method=="POST": return self.json(200,s.cancel(u,m[1]))
                fail(404,"Route inconnue.")
            except ApiError as e: self.json(e.status,{"error":e.message})
            except CacheUnavailable: self.json(503,{"error":"Service de session/panier temporairement indisponible. Réessayez."})
            except Exception:
                logging.exception("Request failed")
                self.json(503,{"error":"Opération interrompue. Réessayez; pour une commande, conservez le même identifiant de tentative."})
        do_GET=do_POST=do_PUT=do_DELETE=dispatch
    return Handler

def notifier(s,stop):
    """Best-effort delivery simulator. A durable work index repairs queue publication."""
    while not stop.is_set():
        try:
            event=s.cache.pop()
            if event:
                # Avoid logging email addresses; demonstrate the queue consumption.
                logging.info("NOTIFICATION confirmation %s (simulation, aucun e-mail envoyé)",event["reservation_id"])
            else: stop.wait(2)
        except Exception:
            logging.warning("Notification consumer unavailable; retrying")
            stop.wait(4)

def recovery_worker(s,stop):
    while not stop.is_set():
        try:
            count=s.recover()
            if count: logging.info("Recovered %s reservation jobs",count)
        except Exception:
            logging.exception("Recovery scan failed; will retry")
        stop.wait(30)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["demo","nosql"],default=os.getenv("APP_MODE","demo"))
    parser.add_argument("--host",default=os.getenv("APP_HOST","127.0.0.1"))
    parser.add_argument("--port",type=int,default=int(os.getenv("APP_PORT","8080")))
    parser.add_argument("--db",default=os.getenv("DEMO_DB","sejoura_demo.sqlite3"))
    parser.add_argument("--no-worker",action="store_true")
    args=parser.parse_args()
    service=make_service(args.mode,args.db)
    stop=threading.Event()
    workers=[]
    if not args.no_worker:
        for target in (notifier,recovery_worker):
            worker=threading.Thread(target=target,args=(service,stop),daemon=True)
            worker.start(); workers.append(worker)
    server=ThreadingHTTPServer((args.host,args.port),handler_for(service))
    print(f"Sejoura [{args.mode}] http://{args.host}:{args.port}",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.server_close()
        stop.set()
        for worker in workers: worker.join(timeout=5)
        service.db.close()
if __name__=="__main__": main()
