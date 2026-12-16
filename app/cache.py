"""Redis and explicitly labeled in-process demo adapters."""
import json, time, threading, os
from collections import deque

class CacheUnavailable(RuntimeError): pass

class MemoryCache:
    def __init__(self):
        self.data, self.queue, self.lock = {}, deque(), threading.RLock()
    def get(self,key):
        with self.lock:
            item=self.data.get(key)
            if item and item[1]>time.monotonic(): return json.loads(item[0])
            self.data.pop(key,None)
    def set(self,key,value,ttl):
        with self.lock: self.data[key]=(json.dumps(value),time.monotonic()+ttl)
    def delete(self,key):
        with self.lock: self.data.pop(key,None)
    def invalidate(self,prefix):
        with self.lock:
            for k in list(self.data):
                if k.startswith(prefix): self.data.pop(k,None)
    def ttl(self,key):
        with self.lock:
            item=self.data.get(key)
            return max(0,int(item[1]-time.monotonic())) if item and item[1]>time.monotonic() else -2
    def enqueue(self,value):
        with self.lock:
            marker="notification:published:"+value["reservation_id"]
            if self.get(marker) is not None: return False
            self.set(marker,True,7*86400); self.queue.append(value); return True
    def pop(self):
        with self.lock: return self.queue.popleft() if self.queue else None
    def ping(self): return True

class RedisCache:
    def __init__(self):
        import redis
        from redis.sentinel import Sentinel
        self.redis=redis
        if os.getenv("REDIS_SENTINELS"):
            hosts=[(h.split(":")[0],int(h.split(":")[1])) for h in os.environ["REDIS_SENTINELS"].split(",")]
            self.client=Sentinel(hosts,socket_timeout=2,decode_responses=True).master_for(
                "sejoura",socket_timeout=2,decode_responses=True)
        else:
            self.client=redis.Redis.from_url(os.getenv("REDIS_URL","redis://redis:6379/0"),decode_responses=True,socket_timeout=3)
    def call(self,fn,*a,**kw):
        try: return fn(*a,**kw)
        except self.redis.RedisError as exc: raise CacheUnavailable("Redis temporairement indisponible") from exc
    def get(self,key):
        raw=self.call(self.client.get,key)
        return json.loads(raw) if raw is not None else None
    def set(self,key,value,ttl): self.call(self.client.set,key,json.dumps(value),ex=ttl)
    def delete(self,key): self.call(self.client.delete,key)
    def invalidate(self,prefix):
        try:
            for key in self.client.scan_iter(match=prefix+"*"): self.client.delete(key)
        except self.redis.RedisError as exc: raise CacheUnavailable("Redis temporairement indisponible") from exc
    def ttl(self,key): return self.call(self.client.ttl,key)
    def enqueue(self,value):
        # Atomic deduplication + publish, so retrying the durable job does not duplicate it.
        lua = "if redis.call('SET', KEYS[1], '1', 'NX', 'EX', ARGV[1]) then redis.call('RPUSH', KEYS[2], ARGV[2]); return 1 else return 0 end"
        return bool(self.call(self.client.eval,lua,2,"notification:published:"+value["reservation_id"],"notifications:queue",7*86400,json.dumps(value)))
    def pop(self):
        raw=self.call(self.client.lpop,"notifications:queue")
        return json.loads(raw) if raw else None
    def ping(self): return self.call(self.client.ping)
