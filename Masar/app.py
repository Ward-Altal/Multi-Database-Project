"""Masar. Run python app.py --live for the four stores, or --rehearse for memory."""

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import traceback
import webbrowser
from collections import Counter
from datetime import date
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import mean
from urllib.parse import urlsplit
from analytics_logic import SEASONS, rank_top, top_days, weekday_averages
from stores import Live, Rehearsal
import config

WEB = Path(__file__).parent / "web"
TRANSITIONS = {"requested": ["confirmed", "cancelled"], "confirmed": ["completed", "cancelled"]}
LOCK = threading.RLock()


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 300000).hex()


def stats(events):
    leads = [e["lead"] for e in events if e.get("lead") is not None]
    return dict(visits=len(events), lead=round(mean(leads), 1) if leads else None, known=len(leads))


def analytics(db):
    events = db.events()
    daily = Counter(date.fromisoformat(e["day"]) for e in events)
    monthly = Counter(e["day"][:7] for e in events)
    counts = Counter(e["site"] for e in events)
    seasons = Counter(SEASONS[int(e["day"][5:7])] for e in events)
    return dict(
        **stats(events),
        top=rank_top(counts, 15),
        days=top_days(daily),
        week=weekday_averages(daily),
        seasons=rank_top(seasons),
        months=sorted(monthly.items()),
        hot=db.hot(),
        sites=db.averages("site", counts),
        guides=db.averages("guide", [g["id"] for g in db.find("guides")]),
    )


def site_page(db, sid, uid):
    start = time.perf_counter()
    site, hit = db.cached(sid, "site", lambda: db.get("sites", sid))
    if not site:
        raise ValueError("Unknown site.")
    tours, listing = db.cached(
        sid, "tours", lambda: sorted(db.find("tours", site=sid), key=lambda t: t["price"])
    )
    network = db.related(sid, uid)
    reviews = db.summary(sid)
    for r in reviews["top"]:
        r["name"] = db.get("visitors", r["visitor"])["name"]
    houses = db.find("houses", city=site["city"])
    metrics = stats(db.events(sid))
    metrics["rating"] = db.averages("site", [sid])[sid]
    db.view(sid)
    return dict(
        site=site,
        tours=tours,
        houses=houses,
        network=network,
        reviews=reviews,
        metrics=metrics,
        replication=config.CASSANDRA_RF if db.live else None,
        consistency=config.CASSANDRA_CL if db.live else None,
        cache=dict(site=hit, tours=listing),
        ms=round(1000 * (time.perf_counter() - start), 1),
        live=db.live,
    )


def public(v):
    return {k: v[k] for k in ("id", "name", "email", "languages", "interests")} if v else None


def auth(db, op, x):
    if op == "demo":
        return "v1"
    email = x.get("email", "").strip().lower()
    pw = x.get("password", "")
    if op == "signup":
        name = x["name"].strip()
        if (
            not 1 <= len(name) <= 60
            or len(email) > 150
            or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
            or not 8 <= len(pw) <= 128
        ):
            raise ValueError("Enter a name, a valid email and an 8–128 character password.")
        interests = [
            i
            for i in [
                "History",
                "Photography",
                "Hiking",
                "Food",
                "Religious",
                "Archaeology",
                "Architecture",
            ]
            if i in x["interests"]
        ]
        langs = [
            l for l in ["Arabic", "English", "French", "German", "Spanish"] if l in x["languages"]
        ]
        if not interests or not langs:
            raise ValueError("Pick at least one interest and language.")
        salt = secrets.token_hex(16)
        uid = secrets.token_hex(12)
        db.add(
            "visitors",
            dict(
                id=uid,
                name=name,
                email=email,
                salt=salt,
                password=digest(pw, salt),
                interests=interests,
                languages=langs,
            ),
        )
        return uid
    matches = db.find("visitors", email=email)
    if (
        not matches
        or "salt" not in matches[0]
        or not hmac.compare_digest(matches[0]["password"], digest(pw, matches[0]["salt"]))
    ):
        raise ValueError("Email or password did not match.")
    return matches[0]["id"]


def action(db, uid, op, x):
    if not uid:
        raise PermissionError("Please sign in first.")
    if op == "book":
        start = date.fromisoformat(x["start"])
        if start < date.today():
            raise ValueError("Choose today or a future date.")
        b = dict(
            id=secrets.token_hex(8),
            visitor=uid,
            status="requested",
            booked=str(date.today()),
            start=str(start),
            created=time.time(),
        )
        if x["kind"] == "tour":
            tour = db.get("tours", x["item"])
            if not tour:
                raise ValueError("Unknown tour.")
            b.update(tour=tour["id"], guide=tour["guide"], site=tour["site"])
        elif x["kind"] == "house":
            end = date.fromisoformat(x["end"])
            if end <= start or not db.get("houses", x["item"]):
                raise ValueError("Select a guesthouse and at least one night.")
            b.update(house=x["item"], end=str(end))
        else:
            raise ValueError("Unknown booking type.")
        db.add("bookings", b)
        return b
    b = db.get("bookings", x["id"])
    if not b or b["visitor"] != uid:
        raise ValueError("Booking unavailable.")
    if op == "status":
        new = x["status"]
        if new not in TRANSITIONS.get(b["status"], []):
            raise ValueError("Invalid status change.")
        db.transition(b, new)
        return dict(b, status=new)
    if op == "review":
        kind, score, body = x["kind"], x["rating"], x["text"].strip()
        if b["status"] != "completed" or kind not in ["guide", "site", "house"] or kind not in b:
            raise ValueError("Only completed services can be reviewed.")
        if type(score) != int or not 1 <= score <= 5 or not 1 <= len(body) <= 500:
            raise ValueError("Choose 1–5 stars and write a short review.")
        r = dict(
            id=b["id"] + "-" + kind,
            booking=b["id"],
            visitor=uid,
            kind=kind,
            target=b[kind],
            rating=score,
            text=body,
        )
        db.add("reviews", r)
        return r
    raise ValueError("Unknown action.")


class Handler(BaseHTTPRequestHandler):
    def send(self, value, code=200, mime="application/json", cookie=None):
        body = (
            value
            if type(value) == bytes
            else json.dumps(value, default=str, ensure_ascii=False).encode()
        )
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Cache-Control", "public,max-age=3600" if mime == "image/png" else "no-store"
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie is not None:
            self.send_header(
                "Set-Cookie",
                f"masar={cookie}; HttpOnly; Path=/; SameSite=Strict"
                + ("" if cookie else "; Max-Age=0"),
            )
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        db = self.server.db
        path = urlsplit(self.path).path
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "application/javascript"),
            "/style.css": ("style.css", "text/css"),
            "/masar.png": ("masar.png", "image/png"),
        }
        if self.command == "GET" and path in files:
            file, mime = files[path]
            return self.send((WEB / file).read_bytes(), mime=mime)
        if path == "/health":
            return self.send(dict(live=db.live))
        if not path.startswith("/api/"):
            return self.send({}, 404)
        op = path[5:]
        c = SimpleCookie(self.headers.get("Cookie", ""))
        token = c["masar"].value if "masar" in c else ""
        x = {}
        if self.command == "POST":
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 8192 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected JSON.")
            x = json.loads(self.rfile.read(size))
            if not isinstance(x, dict) or any(
                type(v) not in (str, int, list)
                or (
                    isinstance(v, list)
                    and (
                        k not in ("languages", "interests")
                        or not all(isinstance(y, str) for y in v)
                    )
                )
                for k, v in x.items()
            ):
                raise ValueError("Invalid input.")
        with LOCK:
            uid = db.session(token)
            if self.command == "POST":
                if op in ("login", "demo", "signup", "logout"):
                    next_uid = auth(db, op, x) if op != "logout" else None
                    db.logout(token)
                    return self.send(dict(ok=True), cookie=db.login(next_uid) if next_uid else "")
                return self.send(action(db, uid, op, x))
            if op == "home":
                return self.send(
                    dict(
                        live=db.live,
                        me=public(db.get("visitors", uid)) if uid else None,
                        sites=sorted(db.find("sites"), key=lambda s: s["id"]),
                        guides=db.find("guides"),
                        today=str(date.today()),
                    )
                )
            if op.startswith("site/"):
                return self.send(site_page(db, op[5:], uid))
            if op == "analytics":
                return self.send(analytics(db))
            if op == "bookings" and uid:
                bookings = sorted(
                    db.find("bookings", visitor=uid),
                    key=lambda b: b.get("created", 0),
                    reverse=True,
                )
                for b in bookings:
                    b["label"] = (
                        db.get("tours", b["tour"])["name"]
                        if "tour" in b
                        else db.get("houses", b["house"])["name"]
                    )
                    b["reviews"] = db.find("reviews", booking=b["id"])
                return self.send(bookings)
            raise PermissionError("Sign in to see your bookings.")

    def do_GET(self):
        try:
            self.handle_request()
        except PermissionError as e:
            self.send(dict(error=str(e)), 401)
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            self.send(dict(error=str(e)), 400)
        except Exception:
            traceback.print_exc()
            self.send(
                dict(
                    error="Service interrupted. Check saved bookings before retrying. Restart to resync."
                ),
                503,
            )

    do_POST = do_GET


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--live", action="store_true")
    modes.add_argument("--rehearse", action="store_true")
    p.add_argument("--open", action="store_true")
    p.add_argument("--port", type=int, default=8080)
    a = p.parse_args()
    print(
        (
            "Connecting to MongoDB, Neo4j, Cassandra and Redis..."
            if a.live
            else "Rehearsal in memory. Changes reset on exit."
        ),
        flush=True,
    )
    server = ThreadingHTTPServer((os.getenv("BIND", "127.0.0.1"), a.port), Handler)
    server.db = Live() if a.live else Rehearsal()
    url = f"http://127.0.0.1:{a.port}/"
    print("Masar is ready at " + url, flush=True)
    if a.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if a.live:
            server.db.close()
