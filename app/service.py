"""Domain logic shared by both database configurations."""
import datetime as dt, hashlib, hmac, secrets, threading, uuid, re, logging
from .storage import uid, dates
from .cache import CacheUnavailable
SESSION_TTL=1800; CART_TTL=7200; PROPERTY_TTL=300; AVAIL_TTL=60
class ApiError(Exception):
    def __init__(self,status,message): self.status=status; self.message=message; super().__init__(message)
def fail(status,message): raise ApiError(status,message)
def public(u): return {k:u[k] for k in ("user_id","email","name","phone")}
def hash_password(pw):
    salt=secrets.token_hex(16)
    return salt+":"+hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),310000).hex()
def password_ok(pw,hash_value):
    try:
        salt,expected=hash_value.split(":")
        return hmac.compare_digest(expected,hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),310000).hex())
    except (ValueError,TypeError): return False
def credentials(data,require_password=True):
    name=str(data.get("name","")).strip(); email=str(data.get("email","")).strip().lower(); phone=str(data.get("phone","")).strip()
    if not (2<=len(name)<=100): fail(400,"Le nom doit contenir 2 à 100 caractères.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or len(email)>254: fail(400,"Adresse e-mail invalide.")
    if len(phone)>40: fail(400,"Téléphone trop long.")
    pw=str(data.get("password",""))
    if require_password and not (8<=len(pw)<=128): fail(400,"Le mot de passe doit contenir 8 à 128 caractères.")
    return name,email,phone,pw
def stay(start,end):
    try: a,b=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    except (ValueError,TypeError): fail(400,"Dates invalides (AAAA-MM-JJ).")
    today=dt.date.today()
    if a<today or b>a+dt.timedelta(days=30) or b<=a or b>today+dt.timedelta(days=365):
        fail(400,"Choisissez 1 à 30 nuits entre aujourd'hui et les 365 prochains jours.")
    return a.isoformat(),b.isoformat(),(b-a).days
def valid_uuid(value):
    try: return str(uuid.UUID(str(value)))
    except (ValueError,TypeError): fail(400,"Identifiant invalide.")
def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
def integer(value,default,minimum,maximum):
    try: result=int(value if value not in (None,"") else default)
    except (TypeError,ValueError): fail(400,"Filtre numérique invalide.")
    if not minimum<=result<=maximum: fail(400,"Valeur de filtre hors limites.")
    return result

class Service:
    def __init__(self,db,cache,mode):
        self.db=db; self.cache=cache; self.mode=mode; self.lock=threading.RLock()
    def cached(self,key,ttl,load):
        try:
            v=self.cache.get(key)
            if v is not None: return v
        except CacheUnavailable: pass
        v=load()
        if v is not None:
            try: self.cache.set(key,v,ttl)
            except CacheUnavailable: pass
        return v
    def invalidate(self,pid):
        try: self.cache.invalidate("availability:"+pid+":")
        except CacheUnavailable: pass
    def login_session(self,u):
        token=secrets.token_urlsafe(32)
        self.cache.set("session:"+token,public(u),SESSION_TTL)
        return {"token":token,"user":public(u),"expires_in":SESSION_TTL}
    def signup(self,data):
        n,e,p,pw=credentials(data)
        u={"user_id":uid(),"email":e,"name":n,"phone":p,"password_hash":hash_password(pw)}
        with self.lock:
            if not self.db.create_user(u): fail(409,"Cet e-mail est déjà utilisé.")
        return self.login_session(u)
    def login(self,data):
        email=str(data.get("email","")).strip().lower(); pw=str(data.get("password",""))
        u=self.db.by_email(email)
        if not u or len(pw)>128 or not password_ok(pw,u["password_hash"]): fail(401,"E-mail ou mot de passe incorrect.")
        return self.login_session(u)
    def auth(self,token):
        if not token: fail(401,"Connectez-vous pour continuer.")
        u=self.cache.get("session:"+token)
        if not u: fail(401,"Session expirée. Reconnectez-vous.")
        return u
    def profile(self,u):
        fresh=self.db.user(u["user_id"])
        if not fresh: fail(401,"Compte introuvable.")
        return public(fresh)
    def update_profile(self,u,token,data):
        n,e,p,_=credentials(data,False)
        with self.lock:
            old=self.db.user(u["user_id"])
            if not old: fail(401,"Compte introuvable.")
            fresh=dict(old,name=n,email=e,phone=p)
            if not self.db.update_user(fresh,old["email"]): fail(409,"Cet e-mail est déjà utilisé.")
            self.cache.set("session:"+token,public(fresh),SESSION_TTL)
            return public(fresh)
    def property(self,pid):
        p=self.cached("property:"+pid,PROPERTY_TTL,lambda:self.db.property(pid))
        if not p: fail(404,"Logement introuvable.")
        return p
    def available(self,pid,start,end,cache=True):
        if not cache: return self.db.available(pid,start,end)
        return self.cached("availability:"+pid+":"+start+":"+end,AVAIL_TTL,lambda:self.db.available(pid,start,end))
    def search(self,filters):
        country=str(filters.get("country","")); city=str(filters.get("city",""))
        rooms=integer(filters.get("rooms"),0,0,20); guests=integer(filters.get("guests"),0,0,30)
        lo=integer(filters.get("min_price"),0,0,100000)*100
        hi=integer(filters.get("max_price"),100000,0,100000)*100
        if lo>hi: fail(400,"Le prix minimum dépasse le maximum.")
        start,end=filters.get("checkin"),filters.get("checkout")
        if start or end: start,end,_=stay(start,end)
        result=[]
        for p in self.db.search(country,city,lo,hi):
            if p["rooms"]<rooms or p["guests"]<guests: continue
            if start and not self.available(p["property_id"],start,end): continue
            result.append(p)
        return result
    def quote(self,pid,start,end,authoritative=False):
        start,end,nights=stay(start,end); p=self.db.property(pid) if authoritative else self.property(pid)
        if not p: fail(404,"Logement introuvable.")
        subtotal=p["price_cents"]*nights
        # 5% service in integer cents, standard half-up rounding.
        fee=(subtotal*5+50)//100
        return {"property_id":pid,"title":p["title"],"checkin":start,"checkout":end,
                "nightly_cents":p["price_cents"],"nights":nights,"service_cents":fee,"total_cents":subtotal+fee}
    def cart_key(self,u): return "cart:"+u["user_id"]
    def cart(self,u):
        items=self.cache.get(self.cart_key(u)) or []
        lines=[]
        for item in items:
            try:
                line=self.quote(item["property_id"],item["checkin"],item["checkout"])
                lines.append(dict(line,item_id=item["item_id"],available=self.available(item["property_id"],item["checkin"],item["checkout"])))
            except ApiError as e:
                lines.append(dict(item,title="Séjour à modifier",available=False,total_cents=0,error=e.message))
        return {"items":lines,"count":len(lines),"total_cents":sum(x["total_cents"] for x in lines)}
    def add_cart(self,u,data):
        pid=str(data.get("property_id","")); q=self.quote(pid,data.get("checkin"),data.get("checkout"))
        if not self.available(pid,q["checkin"],q["checkout"],False): fail(409,"Ces dates ne sont plus disponibles.")
        with self.lock:
            key=self.cart_key(u); items=self.cache.get(key) or []
            if len(items)>=8: fail(400,"Panier limité à 8 séjours.")
            for i in items:
                if i["property_id"]==pid and i["checkin"]<q["checkout"] and q["checkin"]<i["checkout"]: fail(409,"Un séjour de ce logement chevauche déjà le panier.")
            items.append({"item_id":uid(),"property_id":pid,"checkin":q["checkin"],"checkout":q["checkout"]})
            self.cache.set(key,items,CART_TTL)
            return self.cart(u)
    def remove_cart(self,u,id):
        with self.lock:
            key=self.cart_key(u); items=[i for i in (self.cache.get(key) or []) if i["item_id"]!=id]
            if items: self.cache.set(key,items,CART_TTL)
            else: self.cache.delete(key)
            return self.cart(u)
    def release_order(self,o):
        for l in o["lines"]:
            self.db.release(l["property_id"],dates(l["checkin"],l["checkout"]),o["reservation_id"])
            self.invalidate(l["property_id"])
    def finalize_confirmed(self,o):
        """Remove only purchased cart lines; ensure notification is published once."""
        user={"user_id":o["user_id"]}
        key=self.cart_key(user)
        purchased={l["line_id"] for l in o["lines"]}
        remaining=[item for item in (self.cache.get(key) or []) if item["item_id"] not in purchased]
        if remaining:
            self.cache.set(key,remaining,CART_TTL)
        else:
            self.cache.delete(key)
        # Notification is a simulated delivery event. The confirmed order is durable.
        self.cache.enqueue({"type":"confirmation","reservation_id":o["reservation_id"],
                            "total_cents":o["total_cents"]})
        self.db.unschedule(o["reservation_id"])

    def abort(self,o):
        # Record terminal cancellation before releasing only this order's claims.
        self.db.status(o["reservation_id"],"ANNULEE")
        self.release_order(o)
        self.db.unschedule(o["reservation_id"])

    def recover(self,age_seconds=120):
        """A single API worker cleans abandoned durable jobs, including partial cancellation.
        Jobs are bucketed in Cassandra; no full reservation-table scan is required.
        """
        recovered=0
        with self.lock:
            for job in self.db.jobs():
                when=dt.datetime.fromisoformat(job["created_at"].replace("Z","+00:00"))
                if when.tzinfo is None: when=when.replace(tzinfo=dt.timezone.utc)
                if (dt.datetime.now(dt.timezone.utc)-when).total_seconds()<age_seconds: continue
                rid=job["reservation_id"]
                try:
                    o=self.db.order(rid)
                    if o is None: self.db.unschedule(rid)
                    elif o["status"] in ("CONFIRMEE","TERMINEE"): self.finalize_confirmed(o)
                    else: self.abort(o)
                    recovered+=1
                except Exception:
                    logging.exception("Recovery will retry reservation %s",rid)
        return recovered

    def checkout(self,u,data):
        rid=valid_uuid(data.get("request_id"))
        with self.lock:
            old=self.db.order(rid)
            if old:
                if old["user_id"]!=u["user_id"]: fail(404,"Commande introuvable.")
                if old["status"] in ("CONFIRMEE","TERMINEE"):
                    # Idempotent retry: clear only items that belonged to this order.
                    # If Redis was down after confirmation, the durable work index repairs it.
                    try:
                        if self.db.has_job(rid): self.finalize_confirmed(old)
                    except CacheUnavailable: pass
                    return old
                self.abort(old)
                fail(409,"Commande précédente annulée. Relancez une nouvelle réservation.")
            cart=self.cart(u)
            if not cart["items"]: fail(400,"Votre panier est vide.")
            lines=[]
            for item in cart["items"]:
                q=self.quote(item["property_id"],item["checkin"],item["checkout"],authoritative=True)
                if not self.available(q["property_id"],q["checkin"],q["checkout"],False): fail(409,"Un séjour n'est plus disponible; modifiez le panier.")
                # Keep the cart item UUID as its line ID. Recovery can remove exactly these
                # items without destroying a new selection created since confirmation.
                lines.append(dict(q,line_id=item["item_id"]))
            order={"reservation_id":rid,"user_id":u["user_id"],"created_at":now(),"status":"EN_ATTENTE",
                   "total_cents":sum(l["total_cents"] for l in lines),"checkin":min(l["checkin"] for l in lines),"checkout":max(l["checkout"] for l in lines)}
            self.db.schedule(rid,order["created_at"])
            self.db.create_order(order,lines)
            for l in lines:
                if not self.db.claim(l["property_id"],dates(l["checkin"],l["checkout"]),rid):
                    self.abort(dict(order,lines=lines))
                    fail(409,"Les dates viennent d'être réservées. Modifiez le panier.")
                self.invalidate(l["property_id"])
            self.db.status(rid,"CONFIRMEE")
            confirmed=self.db.order(rid)
            if not confirmed or confirmed["status"]!="CONFIRMEE":
                raise RuntimeError("Confirmation not yet readable")
            try: self.finalize_confirmed(confirmed)
            except CacheUnavailable: pass
            return confirmed
    def history(self,u):
        with self.lock:
            result=self.db.history(u["user_id"])
            for o in result:
                if o["status"]=="CONFIRMEE" and o["checkout"]<=dt.date.today().isoformat():
                    self.db.status(o["reservation_id"],"TERMINEE"); o["status"]="TERMINEE"
            return result
    def cancel(self,u,rid):
        rid=valid_uuid(rid)
        with self.lock:
            o=self.db.order(rid)
            if not o or o["user_id"]!=u["user_id"]: fail(404,"Commande introuvable.")
            if o["status"]=="TERMINEE" or (o["status"]=="CONFIRMEE" and o["checkin"]<=dt.date.today().isoformat()): fail(409,"Séjour commencé ou terminé : annulation indisponible.")
            # Mark cancelled first, then release; repeated cancellation resumes cleanup.
            self.db.schedule(rid,now()); self.abort(o)
            return self.db.order(rid)
    def favorites(self,u): return [self.property(pid) for pid in self.db.favorites(u["user_id"])]
    def favorite(self,u,pid,add):
        self.property(pid); self.db.favorite(u["user_id"],pid,add)
        return self.favorites(u)
