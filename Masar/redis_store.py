"""Redis (key-value) store for the Caching Layer: sessions, cached pages, hot sites.

Catalog entries can be rebuilt from MongoDB. Losing Redis also loses the active
sessions and view rankings, so a Redis failure can interrupt the demo.

Key patterns
  session:{token}            HASH   visitor_id, language, created_at, last_seen ... (TTL 30 min, sliding)
  sessions:active            ZSET   token -> last_seen timestamp (to count active sessions)
  cache:site:{site_id}       STRING JSON of the site page data (TTL 5 min + jitter)
  cache:sitestats:{site_id}  STRING JSON of Cassandra stats for the site (TTL 60 s)
  cache:tours:{site_id}      STRING JSON of the tour listing for a site (TTL 2 min)
  lock:{cache key}           STRING short lock to stop cache stampedes (TTL 5 s)
  hot:sites:all              ZSET   site_id -> number of views
  hot:sites:{YYYY-MM-DD}     ZSET   daily views (TTL 8 days) to compute "hot this week"
  stats:cache                HASH   hits / misses counters
"""

import datetime as dt
import json
import random
import time
import uuid

import redis

import config

# Atomic "touch if exists": refreshes last_seen and the TTL only when the session is
# still alive, so an expired session can never be resurrected by a late request.
TOUCH_LUA = """
if redis.call('EXISTS', KEYS[1]) == 0 then return 0 end
redis.call('HSET', KEYS[1], 'last_seen', ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""


class RedisStore:
    def __init__(self, url=None, session_ttl=1800, site_ttl=300, tours_ttl=120, stats_ttl=60):
        self.r = redis.Redis.from_url(url or config.REDIS_URL, decode_responses=True)
        self.session_ttl, self.site_ttl = session_ttl, site_ttl
        self.tours_ttl, self.stats_ttl = tours_ttl, stats_ttl
        self._touch = self.r.register_script(TOUCH_LUA)

    def ping(self):
        return self.r.ping()

    # ---------------------------------------------------------------- sessions
    @staticmethod
    def _skey(token):
        return f"session:{token}"

    def create_session(self, visitor_id, language="ar", **extra):
        """CREATE a session; returns the opaque token the client keeps."""
        token = uuid.uuid4().hex
        now = int(time.time())
        data = {"visitor_id": visitor_id, "language": language, "created_at": now, "last_seen": now}
        data.update({k: v for k, v in extra.items() if v is not None})
        pipe = self.r.pipeline()
        pipe.hset(self._skey(token), mapping=data)
        pipe.expire(self._skey(token), self.session_ttl)
        pipe.zadd("sessions:active", {token: now})
        pipe.execute()
        return token

    def get_session(self, token):
        """READ a session and slide its expiry. Returns None if missing/expired."""
        data = self.r.hgetall(self._skey(token))
        if not data:
            self.r.zrem("sessions:active", token)
            return None
        now = int(time.time())
        if not self._touch(keys=[self._skey(token)], args=[now, self.session_ttl]):
            return None  # expired between the read and the touch
        self.r.zadd("sessions:active", {token: now})
        data["last_seen"] = str(now)
        return data

    def update_session(self, token, **fields):
        """UPDATE fields of a live session (e.g. last viewed site, language)."""
        if not self._touch(keys=[self._skey(token)], args=[int(time.time()), self.session_ttl]):
            return False
        self.r.hset(self._skey(token), mapping={k: v for k, v in fields.items() if v is not None})
        return True

    def destroy_session(self, token):
        """DELETE (logout)."""
        pipe = self.r.pipeline()
        pipe.delete(self._skey(token))
        pipe.zrem("sessions:active", token)
        pipe.execute()

    def active_session_count(self):
        """Sessions seen within the TTL window. Dead entries are trimmed first because a
        ZSET member does not expire when its session hash does."""
        cutoff = int(time.time()) - self.session_ttl
        pipe = self.r.pipeline()
        pipe.zremrangebyscore("sessions:active", "-inf", cutoff)
        pipe.zcard("sessions:active")
        return pipe.execute()[1]

    def session_ttl_left(self, token):
        return self.r.ttl(self._skey(token))

    # ----------------------------------------------------------- cache-aside
    @staticmethod
    def site_key(site_id):
        return f"cache:site:{site_id}"

    @staticmethod
    def sitestats_key(site_id):
        return f"cache:sitestats:{site_id}"

    @staticmethod
    def tours_key(site_id):
        return f"cache:tours:{site_id.lower()}"

    @staticmethod
    def _jitter(ttl):
        """Random extra 0-10% so many keys written together do not all expire together."""
        return ttl + random.randint(0, max(1, ttl // 10))

    def get_or_load(self, key, loader, ttl):
        """Cache-aside. On a miss, one caller loads from the source of truth while the
        others briefly wait (simple lock) - this prevents a cache stampede."""
        raw = self.r.get(key)
        if raw is not None:
            self.r.hincrby("stats:cache", "hits", 1)
            return json.loads(raw)
        self.r.hincrby("stats:cache", "misses", 1)
        lock = f"lock:{key}"
        got_lock = self.r.set(lock, "1", nx=True, ex=5)
        if not got_lock:
            for _ in range(20):
                time.sleep(0.05)
                raw = self.r.get(key)
                if raw is not None:
                    return json.loads(raw)
        try:
            value = loader()
            self.r.set(
                key, json.dumps(value, default=str, ensure_ascii=False), ex=self._jitter(ttl)
            )
        finally:
            if got_lock:
                self.r.delete(lock)
        return value

    def get_site(self, site_id, loader):
        return self.get_or_load(self.site_key(site_id), loader, self.site_ttl)

    def get_site_stats(self, site_id, loader):
        return self.get_or_load(self.sitestats_key(site_id), loader, self.stats_ttl)

    def get_tours(self, site_id, loader):
        return self.get_or_load(self.tours_key(site_id), loader, self.tours_ttl)

    def invalidate(self, *keys):
        """Call after the source of truth changes (e.g. a site or tour is edited in MongoDB)."""
        return self.r.delete(*keys) if keys else 0

    def invalidate_site(self, site_id):
        return self.invalidate(self.site_key(site_id), self.sitestats_key(site_id))

    def cache_stats(self):
        s = self.r.hgetall("stats:cache")
        hits, misses = int(s.get("hits", 0)), int(s.get("misses", 0))
        total = hits + misses
        return {
            "hits": hits,
            "misses": misses,
            "hit_ratio_pct": round(100 * hits / total, 1) if total else None,
        }

    # ------------------------------------------------------------ hot sites
    def record_site_view(self, site_id):
        """Count a page view in the all-time and the daily leaderboards (one round trip)."""
        daykey = f"hot:sites:{dt.date.today().isoformat()}"
        pipe = self.r.pipeline()
        pipe.zincrby("hot:sites:all", 1, site_id)
        pipe.zincrby(daykey, 1, site_id)
        pipe.expire(daykey, 8 * 86400)
        pipe.execute()

    def top_hot_sites(self, n=5, days=None):
        """Top-N most viewed sites; days=None -> all time, days=7 -> last 7 days.
        The 7-day view merges daily ZSETs with ZUNIONSTORE (a Redis-side aggregation)."""
        if days is None:
            rows = self.r.zrevrange("hot:sites:all", 0, n - 1, withscores=True)
        else:
            today = dt.date.today()
            keys = [f"hot:sites:{(today - dt.timedelta(days=i)).isoformat()}" for i in range(days)]
            dest = f"hot:tmp:{days}"
            pipe = self.r.pipeline()
            pipe.zunionstore(dest, keys)
            pipe.expire(dest, 30)
            pipe.zrevrange(dest, 0, n - 1, withscores=True)
            rows = pipe.execute()[2]
        return [(site, int(score)) for site, score in rows]

    # ----------------------------------------------------------------- admin
    def reset(self):
        """Delete only this project's keys (used by the demo)."""
        for pattern in (
            "session:*",
            "sessions:active",
            "cache:*",
            "lock:*",
            "hot:*",
            "stats:cache",
        ):
            for key in self.r.scan_iter(match=pattern):
                self.r.delete(key)
