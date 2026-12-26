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
INTERESTS = ["History", "Photography", "Hiking", "Food", "Religious", "Archaeology", "Architecture"]
LANGUAGES = ["Arabic", "English", "French", "German", "Spanish"]


def site_page(db, sid, uid):
    """Build one site response. sid identifies the site and uid identifies the visitor."""
    start = time.perf_counter()

    # Redis checks each listing. A miss calls the matching MongoDB loader.
    def load_site():
        return db.get("sites", sid)

    def load_tours():
        tours = db.find("tours", site=sid)
        return sorted(tours, key=lambda tour: tour["price"])

    site, site_cache = db.cached(sid, "site", load_site)
    if not site:
        raise ValueError("Unknown site.")
    tours, tour_cache = db.cached(sid, "tours", load_tours)

    # Neo4j finds nearby sites, guides and personalized recommendations.
    network = db.related(sid, uid)

    # MongoDB supplies written reviews, authors and guesthouses.
    reviews = db.summary(sid)
    for review in reviews["top"]:
        author = db.get("visitors", review["visitor"])
        review["name"] = author["name"]
    houses = db.find("houses", city=site["city"])

    # Cassandra supplies visit events and rating averages.
    metrics = stats(db.events(sid))
    ratings = db.averages("site", [sid])
    metrics["rating"] = ratings[sid]

    # Redis counts this page view. Only completing a tour adds a visit.
    db.view(sid)
    elapsed_ms = (time.perf_counter() - start) * 1000
    return dict(
        site=site, tours=tours, houses=houses, network=network,
        reviews=reviews, metrics=metrics,
        cache=dict(site=site_cache, tours=tour_cache),
        ms=round(elapsed_ms, 1), live=db.live,
        replication=config.CASSANDRA_RF if db.live else None,
        consistency=config.CASSANDRA_CL if db.live else None,
    )


def stats(events):
    leads = [event["lead"] for event in events if event.get("lead") is not None]
    average = round(mean(leads), 1) if leads else None
    return dict(visits=len(events), lead=average, known=len(leads))


def analytics(db):
    events = db.events()
    daily = Counter()
    monthly = Counter()
    counts = Counter()
    seasons = Counter()
    for event in events:
        day = date.fromisoformat(event["day"])
        daily[day] += 1
        monthly[event["day"][:7]] += 1
        counts[event["site"]] += 1
        seasons[SEASONS[day.month]] += 1

    guide_ids = [guide["id"] for guide in db.find("guides")]
    return dict(
        **stats(events),
        top=rank_top(counts, 15),
        days=top_days(daily),
        week=weekday_averages(daily),
        seasons=rank_top(seasons),
        months=sorted(monthly.items()),
        hot=db.hot(),
        sites=db.averages("site", counts),
        guides=db.averages("guide", guide_ids),
    )


def create_booking(db, uid, data):
    start = date.fromisoformat(data["start"])
    if start < date.today():
        raise ValueError("Choose today or a future date.")
    booking = dict(
        id=secrets.token_hex(8),
        visitor=uid,
        status="requested",
        booked=str(date.today()),
        start=str(start),
        created=time.time(),
    )
    if data["kind"] == "tour":
        tour = db.get("tours", data["item"])
        if not tour:
            raise ValueError("Unknown tour.")
        booking.update(tour=tour["id"], guide=tour["guide"], site=tour["site"])
    elif data["kind"] == "house":
        end = date.fromisoformat(data["end"])
        if end <= start or not db.get("houses", data["item"]):
            raise ValueError("Select a guesthouse and at least one night.")
        booking.update(house=data["item"], end=str(end))
    else:
        raise ValueError("Unknown booking type.")
    db.add("bookings", booking)
    return booking


def add_review(db, uid, booking, data):
    kind = data["kind"]
    score = data["rating"]
    body = data["text"].strip()
    if booking["status"] != "completed" or kind not in ("guide", "site", "house") or kind not in booking:
        raise ValueError("Only completed services can be reviewed.")
    if type(score) != int or not 1 <= score <= 5 or not 1 <= len(body) <= 500:
        raise ValueError("Choose 1–5 stars and write a short review.")

    review = dict(
        id=booking["id"] + "-" + kind,
        booking=booking["id"], visitor=uid,
        kind=kind, target=booking[kind], rating=score, text=body,
    )
    db.add("reviews", review)
    return review


def action(db, uid, op, x):
    """Check ownership before changing a booking or reviewing it."""
    if not uid:
        raise PermissionError("Please sign in first.")
    if op == "book":
        return create_booking(db, uid, x)

    booking = db.get("bookings", x["id"])
    if not booking or booking["visitor"] != uid:
        raise ValueError("Booking unavailable.")

    if op == "status":
        new_status = x["status"]
        allowed = TRANSITIONS.get(booking["status"], [])
        if new_status not in allowed:
            raise ValueError("Invalid status change.")
        # Live.transition updates MongoDB, then Neo4j and any new Cassandra visit.
        db.transition(booking, new_status)
        return dict(booking, status=new_status)

    if op == "review":
        return add_review(db, uid, booking, x)
    raise ValueError("Unknown action.")


def my_bookings(db, uid):
    bookings = db.find("bookings", visitor=uid)
    bookings.sort(key=lambda booking: booking.get("created", 0), reverse=True)
    for booking in bookings:
        if "tour" in booking:
            item = db.get("tours", booking["tour"])
        else:
            item = db.get("houses", booking["house"])
        booking["label"] = item["name"]
        booking["reviews"] = db.find("reviews", booking=booking["id"])
    return bookings


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 300000).hex()


def public(v):
    if not v:
        return None
    fields = ("id", "name", "email", "languages", "interests")
    return {field: v[field] for field in fields}


def signup(db, data, email, password):
    name = data["name"].strip()
    if (
        not 1 <= len(name) <= 60
        or len(email) > 150
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        or not 8 <= len(password) <= 128
    ):
        raise ValueError("Enter a name, a valid email and an 8–128 character password.")
    interests = [item for item in INTERESTS if item in data["interests"]]
    langs = [item for item in LANGUAGES if item in data["languages"]]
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
            password=digest(password, salt),
            interests=interests,
            languages=langs,
        ),
    )
    return uid


def auth(db, op, x):
    if op == "demo":
        return "v1"
    email = x.get("email", "").strip().lower()
    password = x.get("password", "")
    if op == "signup":
        return signup(db, x, email, password)

    matches = db.find("visitors", email=email)
    if not matches or "salt" not in matches[0]:
        raise ValueError("Email or password did not match.")
    visitor = matches[0]
    if not hmac.compare_digest(visitor["password"], digest(password, visitor["salt"])):
        raise ValueError("Email or password did not match.")
    return visitor["id"]


def read_page(db, uid, op):
    """Map a GET operation to the data the browser needs."""
    if op.startswith("site/"):
        site_id = op.removeprefix("site/")
        return site_page(db, site_id, uid)
    if op == "analytics":
        return analytics(db)
    if op == "bookings" and uid:
        return my_bookings(db, uid)
    if op == "home":
        return dict(
            live=db.live,
            me=public(db.get("visitors", uid)) if uid else None,
            sites=sorted(db.find("sites"), key=lambda site: site["id"]),
            guides=db.find("guides"),
            today=str(date.today()),
        )
    raise PermissionError("Sign in to see your bookings.")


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

    def read_form(self):
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 8192 or self.headers.get_content_type() != "application/json":
            raise ValueError("Expected JSON.")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("Invalid input.")
        for key, value in data.items():
            if type(value) in (str, int):
                continue
            if key not in ("languages", "interests") or not isinstance(value, list):
                raise ValueError("Invalid input.")
            if not all(isinstance(item, str) for item in value):
                raise ValueError("Invalid input.")
        return data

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
        op = path.removeprefix("/api/")
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies["masar"].value if "masar" in cookies else ""
        data = self.read_form() if self.command == "POST" else {}

        with LOCK:
            uid = db.session(token)
            if self.command == "GET":
                return self.send(read_page(db, uid, op))
            if op == "logout":
                db.logout(token)
                return self.send({"ok": True}, cookie="")
            if op in ("login", "demo", "signup"):
                visitor_id = auth(db, op, data)
                db.logout(token)
                return self.send({"ok": True}, cookie=db.login(visitor_id))
            return self.send(action(db, uid, op, data))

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


def main():
    p = argparse.ArgumentParser()
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--live", action="store_true")
    modes.add_argument("--rehearse", action="store_true")
    p.add_argument("--open", action="store_true")
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    if args.live:
        print("Connecting to MongoDB, Neo4j, Cassandra and Redis...", flush=True)
    else:
        print("Rehearsal in memory. Changes reset on exit.", flush=True)
    server = ThreadingHTTPServer((os.getenv("BIND", "127.0.0.1"), args.port), Handler)
    server.db = Live() if args.live else Rehearsal()
    url = f"http://127.0.0.1:{args.port}/"
    print("Masar is ready at " + url, flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if args.live:
            server.db.close()


if __name__ == "__main__":
    main()
