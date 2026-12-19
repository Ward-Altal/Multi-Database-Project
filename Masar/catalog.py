"""One deterministic catalog from the team's three naming schemes."""

import csv
import json
from datetime import date
from pathlib import Path
from sample_data import generate, SITES, GUIDES

BASE = Path(__file__).parent / "data"
GRAPH = dict(
    zip(
        "s1 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 s12".split(),
        "s01 s08 s13 s07 s09 s06 s14 s03 s02 s05 s15 s04".split(),
    )
)
MONGO = {1: "s02", 2: "s03", 3: "s01", 4: "s06"}
AR = [
    "كنيسة المهد",
    "قصر هشام",
    "تل السلطان",
    "سبسطية",
    "البلدة القديمة في نابلس",
    "البلدة القديمة في الخليل",
    "مدرجات بتير",
    "هيروديون",
    "دير مار سابا",
    "دير قرنطل",
    "رام الله القديمة",
    "كنيسة برقين",
    "برك سليمان",
    "الحرم الإبراهيمي",
    "بئر يعقوب",
]
DESCRIPTIONS = [
    "Explore the church beside Manger Square and the streets around Bethlehem’s old centre.",
    "Follow the mosaic floors of an Umayyad palace through the remains of a courtyard and bath complex.",
    "Explore the ancient settlement mound and its layers of early building in the Jericho oasis.",
    "Walk among stone columns and hillside ruins with views across the surrounding olive groves.",
    "Follow the market lanes past courtyards, soap workshops and sweet shops.",
    "A walk through the vaulted markets and stone alleys of Hebron’s historic centre.",
    "Trace a hillside pattern of stone terraces and irrigation channels.",
    "Explore a hilltop archaeological complex overlooking the Bethlehem countryside.",
    "See the monastery from a viewpoint across the steep desert valley.",
    "Look up at the cliffside monastery above the Jericho plain.",
    "Discover stone houses, courtyards and lanes in the old town.",
    "Explore a stone church and its courtyard in the village of Burqin.",
    "Follow the edges of three historic reservoirs in the Bethlehem hills.",
    "Study the monumental stone walls and architecture in the heart of Hebron.",
    "Explore the church and the well associated with local religious tradition.",
]


def rows(file):
    with (BASE / (file + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def seed():
    raw = json.loads((BASE / "mongo.json").read_text(encoding="utf8"))
    cities = {x["id"]: x["name"] for x in rows("cities")}
    sites = {sid: dict(id=sid, name=n, city=c, tags=[]) for sid, n, c, _ in SITES}
    for x in rows("sites"):
        sid = GRAPH[x["id"]]
        s = sites.setdefault(sid, dict(id=sid, name=x["name"], city=cities[x["city_id"]], tags=[]))
        s.update(lat=float(x["lat"]), lon=float(x["lon"]), type=x["type"])
    for sid, lat, lon, kind in [
        ("s10", 31.874, 35.431, "Religious"),
        ("s11", 31.904, 35.196, "Historical"),
        ("s12", 32.454, 35.261, "Religious"),
    ]:
        sites[sid].update(
            lat=lat, lon=lon, type=kind, tags=[kind if kind == "Religious" else "History"]
        )
    for x in rows("site_tags"):
        sites[GRAPH[x["site_id"]]]["tags"].append(x["interest"])
    for x in raw["sites"]:
        sites[MONGO[x["_id"]]]["arabic_description"] = x["description"]
    for s in sites.values():
        j = int(s["id"][1:]) - 1
        s.update(ar=AR[j], description=DESCRIPTIONS[j])
    guides, houses, tours, visitors, bookings, reviews = {}, {}, {}, {}, {}, {}

    def provider(bucket, k, name, city, services, desc, **kw):
        bucket[k] = dict(
            id=k,
            name=name,
            city=city,
            services=services,
            description=desc,
            photos=[dict(file=k + ".jpg", caption=name + " in " + city)],
            **kw,
        )

    for k, (name, covers) in GUIDES.items():
        city = sites[covers[0]]["city"]
        provider(
            guides,
            k,
            name,
            city,
            ["Walking tours", "Private groups"],
            "Local heritage guide based in " + city + ".",
            covers=covers,
            languages=["Arabic", "English"],
        )
    for x in rows("guides"):
        k = "ng" + x["id"][1:]
        covers = [GRAPH[r["site_id"]] for r in rows("guide_covers") if r["guide_id"] == x["id"]]
        provider(
            guides,
            k,
            x["name"],
            cities[x["city_id"]],
            ["Cultural walks"],
            "Guided walks on local history.",
            languages=x["languages"].split(";"),
            covers=covers,
        )
    for x in rows("guesthouses"):
        provider(
            houses,
            x["id"],
            x["name"],
            cities[x["city_id"]],
            ["Wi-Fi", "Breakfast"],
            "Family guesthouse near the old town.",
            price=200,
        )
    for k, city in [("h4", "Jenin"), ("h5", "Ramallah")]:
        provider(
            houses,
            k,
            city + " Courtyard House",
            city,
            ["Breakfast", "Garden"],
            "A quiet courtyard stay.",
            price=190,
        )
    for x in raw["houses"]:
        k = "mh" + str(x.pop("_id"))
        x["city"] = {"أريحا": "Jericho", "بيت لحم": "Bethlehem"}[x["city"]]
        houses[k] = dict(id=k, **x)
    for x in raw["guides"]:
        i = x.pop("_id")
        k = "mg" + str(i)
        covers = [MONGO[t["site"]] for t in raw["tours"] if t["guide"] == i]
        guides[k] = dict(id=k, covers=covers, city=sites[covers[0]]["city"], **x)
    for x in raw["tours"]:
        k = "mt" + str(x.pop("_id"))
        x.update(site=MONGO[x["site"]], guide="mg" + str(x["guide"]))
        tours[k] = dict(id=k, **x)
    for g in guides.values():
        if g["id"].startswith("mg"):
            continue
        for sid in g["covers"]:
            k = g["id"] + "-" + sid
            tours[k] = dict(
                id=k,
                name=sites[sid]["name"] + " walk",
                guide=g["id"],
                site=sid,
                hours=2,
                price=55 + 5 * (len(tours) % 6),
            )
    for x in rows("visitors"):
        k = x["id"]
        visitors[k] = dict(
            id=k,
            name=x["name"],
            country=x["country"],
            languages=[x["language"]],
            email=k + "@example.org",
            interests=[r["interest"] for r in rows("visitor_interests") if r["visitor_id"] == k],
        )
    for x in raw["visitors"]:
        k = "mv" + str(x.pop("_id"))
        x["interests"] = [
            {"تاريخ": "History", "عمارة": "Architecture", "تصوير": "Photography"}[i]
            for i in x["interests"]
        ]
        visitors[k] = dict(id=k, **x)
    for op, i, *args in raw["actions"]:
        k = "mb" + str(i)
        if op.startswith("book"):
            v, p, day, start, *end = args
            b = bookings[k] = dict(
                id=k, visitor="mv" + str(v), booked=day, start=start, status="requested"
            )
            if end:
                b.update(house="mh" + str(p), end=end[0])
            else:
                t = tours["mt" + str(p)]
                b.update(tour=t["id"], site=t["site"], guide=t["guide"])
        elif op == "review":
            v, kind, score, body = args
            rid = k + "-" + kind
            reviews[rid] = dict(
                id=rid,
                visitor="mv" + str(v),
                booking=k,
                kind=kind,
                target=bookings[k][kind],
                rating=score,
                text=body,
            )
        else:
            bookings[k]["status"] = {
                "confirmBooking": "confirmed",
                "complete": "completed",
                "cancel": "cancelled",
            }[op]
    # Preserve the independent graph observations. No made-up booking lead times.
    visits = []
    for i, x in enumerate(rows("visits")):
        visits.append(
            dict(
                id="nv" + str(i),
                visitor=x["visitor_id"],
                site=GRAPH[x["site_id"]],
                day=x["date"],
                rating=int(x["rating"]),
            )
        )
    for i in range(1, 301):
        k = f"v{i:04d}"
        visitors[k] = dict(
            id=k,
            name=f"Visitor {i:03d}",
            email=k + "@example.org",
            languages=["Arabic"],
            interests=[["History", "Food", "Hiking", "Photography"][i % 4]],
        )
    events, _ = generate(end=date(2025, 12, 31), base=3)
    for x in events:
        d = x["visit_ts"].date()
        visits.append(
            dict(
                id=x["booking_id"],
                visitor=x["visitor_id"],
                site=x["site_id"],
                guide=x["guide_id"],
                day=str(d),
                lead=x["lead_days"],
            )
        )
    return (
        dict(
            sites=sites,
            guides=guides,
            houses=houses,
            tours=tours,
            visitors=visitors,
            bookings=bookings,
            reviews=reviews,
        ),
        visits,
    )


def event(b):
    return dict(
        id=b["id"],
        site=b["site"],
        visitor=b["visitor"],
        guide=b["guide"],
        day=b["start"],
        lead=(date.fromisoformat(b["start"]) - date.fromisoformat(b["booked"])).days,
    )
