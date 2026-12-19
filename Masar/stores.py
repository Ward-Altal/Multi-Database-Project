"""Repository interface for the live service and a dependency-free rehearsal."""

import math
import os
import time
import uuid
from collections import Counter
from statistics import mean
from catalog import seed, event


class Rehearsal:
    live = False

    def __init__(self):
        self.data, self.history = seed()
        self.sessions = {}
        self.cache = {}
        self.views = Counter()

    def find(self, table, **where):
        return [
            dict(x)
            for x in self.data[table].values()
            if all(x.get(k) == v for k, v in where.items())
        ]

    def get(self, table, key):
        return self.data[table].get(key)

    def add(self, table, x):
        if self.get(table, x["id"]) or (table == "visitors" and self.find(table, email=x["email"])):
            raise ValueError("That record already exists.")
        self.data[table][x["id"]] = x

    def transition(self, b, new):
        self.data["bookings"][b["id"]] = dict(b, status=new)

    def events(self, sid=None):
        events = self.history + [
            event(b) for b in self.find("bookings", status="completed") if "site" in b
        ]
        return [e for e in events if not sid or e["site"] == sid]

    def averages(self, kind, keys):
        out = {}
        for k in keys:
            scores = [r["rating"] for r in self.find("reviews", kind=kind, target=k)]
            out[k] = round(mean(scores), 2) if scores else None
        return out

    def related(self, sid, uid):
        s = self.get("sites", sid)
        nearby = []
        for n in self.find("sites"):
            a, b, c = map(math.radians, (s["lat"], n["lat"], s["lon"] - n["lon"]))
            km = 12742 * math.asin(
                math.sqrt(
                    math.sin((a - b) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(c / 2) ** 2
                )
            )
            if n["id"] != sid and km < 20:
                nearby.append(dict(id=n["id"], km=round(km, 1)))
        profile = self.get("visitors", uid)
        peers = Counter()
        if profile:
            interests = set(profile["interests"])
            common = sorted(
                [
                    (-len(interests.intersection(v["interests"])), v["id"])
                    for v in self.find("visitors")
                    if v["id"] != uid and interests.intersection(v["interests"])
                ]
            )
            others = {k for _, k in common[:20]}
            events = self.events()
            seen = {e["site"] for e in events if e["visitor"] == uid} | {sid}
            for k, site in {(e["visitor"], e["site"]) for e in events}:
                if k in others and site not in seen:
                    peers[site] += 1
        return dict(
            nearby=sorted(nearby, key=lambda x: (x["km"], x["id"]))[:4],
            guides=sorted(g["id"] for g in self.find("guides") if sid in g["covers"]),
            recommended=[
                dict(id=k, peers=n)
                for k, n in sorted(peers.items(), key=lambda x: (-x[1], x[0]))[:3]
            ],
        )

    def summary(self, sid):
        reviews = sorted(
            self.find("reviews", kind="site", target=sid), key=lambda r: (-r["rating"], r["id"])
        )
        return dict(top=reviews[:4], count=len(reviews))

    def login(self, uid):
        token = uuid.uuid4().hex
        self.sessions[token] = (time.time() + 1800, uid)
        return token

    def session(self, token):
        expiry, uid = self.sessions.get(token, (0, None))
        if expiry > time.time():
            self.sessions[token] = (time.time() + 1800, uid)
            return uid

    def logout(self, token):
        self.sessions.pop(token, None)

    def cached(self, sid, kind, load):
        expires, value = self.cache.get((sid, kind), (0, None))
        if expires > time.time():
            return value, "HIT"
        value = load()
        self.cache[sid, kind] = (time.time() + (300 if kind == "site" else 120), value)
        return value, "MISS"

    def view(self, sid):
        self.views[sid] += 1

    def hot(self):
        return self.views.most_common(5)


class Live:
    live = True

    def __init__(self):
        from pymongo import MongoClient
        from redis_store import RedisStore
        from graph import Graph
        from wide import Wide

        self.db = MongoClient(
            os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=5000
        ).masar
        self.db.command("ping")
        self.redis = RedisStore()
        self.redis.ping()
        self.graph = Graph(
            os.getenv("NEO4J_URI", "bolt://localhost:7687"), os.getenv("NEO4J_PASSWORD")
        )
        self.wide = Wide()
        self.db.visitors.create_index("email", unique=True)
        self.db.tours.create_index([("site", 1), ("price", 1)])
        self.db.bookings.create_index([("visitor", 1), ("status", 1)])
        self.db.reviews.create_index([("kind", 1), ("target", 1), ("rating", -1), ("id", 1)])
        self.db.reviews.create_index([("booking", 1), ("kind", 1)], unique=True)
        data, history = seed()
        from pymongo import UpdateOne

        for table, items in data.items():
            self.db[table].bulk_write(
                [UpdateOne({"_id": k}, {"$setOnInsert": x}, upsert=True) for k, x in items.items()]
            )
            data[table] = {x["id"]: x for x in self.find(table)}
        history.extend(
            event(b)
            for b in data["bookings"].values()
            if "site" in b and b["status"] == "completed"
        )
        self.graph.setup(data, history)
        self.wide.visits(history)
        self.wide.ratings(data["reviews"].values())
        for k in data["sites"]:
            self.redis.invalidate(self.redis.site_key(k), self.redis.tours_key(k))

    def find(self, table, **where):
        return list(self.db[table].find(where, {"_id": 0}))

    def get(self, table, key):
        return self.db[table].find_one({"_id": key}, {"_id": 0})

    def add(self, table, x):
        from pymongo.errors import DuplicateKeyError

        try:
            self.db[table].insert_one(dict(x, _id=x["id"]))
        except DuplicateKeyError:
            raise ValueError("That email or review already exists.") from None
        if table == "visitors":
            self.graph.people([x])
        if table == "bookings":
            self.graph.booking(x)
        if table == "reviews":
            self.wide.ratings([x])

    def transition(self, b, new):
        updated = self.db.bookings.update_one(
            {"_id": b["id"], "status": b["status"]}, {"$set": {"status": new}}
        )
        if not updated.modified_count:
            raise ValueError("Booking changed. Refresh your bookings.")
        self.graph.booking(dict(b, status=new))
        if new == "completed" and "site" in b:
            self.graph.visits([event(b)])
            self.wide.visits([event(b)])

    def summary(self, sid):
        return next(
            self.db.reviews.aggregate(
                [
                    {"$match": {"kind": "site", "target": sid}},
                    {"$sort": {"rating": -1, "id": 1}},
                    {
                        "$facet": {
                            "top": [{"$limit": 4}, {"$project": {"_id": 0}}],
                            "totals": [{"$count": "n"}],
                        }
                    },
                    {
                        "$project": {
                            "top": 1,
                            "count": {"$ifNull": [{"$arrayElemAt": ["$totals.n", 0]}, 0]},
                        }
                    },
                ]
            )
        )

    def related(self, sid, uid):
        return self.graph.related(sid, uid)

    def averages(self, kind, keys):
        return self.wide.averages(kind, keys)

    def events(self, sid=None):
        return self.wide.events(sid)

    def login(self, uid):
        return self.redis.create_session(uid)

    def session(self, token):
        return (self.redis.get_session(token) or {}).get("visitor_id") if token else None

    def logout(self, token):
        if token:
            self.redis.destroy_session(token)

    def view(self, sid):
        self.redis.record_site_view(sid)

    def hot(self):
        return self.redis.top_hot_sites(days=7)

    def cached(self, sid, kind, load):
        status = "HIT"

        def fetch():
            nonlocal status
            status = "MISS"
            return load()

        value = (self.redis.get_site if kind == "site" else self.redis.get_tours)(sid, fetch)
        return value, status

    def close(self):
        self.db.client.close()
        self.graph.driver.close()
        self.wide.cluster.shutdown()
        self.redis.r.close()
