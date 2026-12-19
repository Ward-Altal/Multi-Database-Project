"""Deterministic, realistic sample data for the heritage tourism platform.

Real heritage sites in Palestine, fictional guides and visitors. Visits follow
realistic patterns: peak seasons (spring, autumn, Christmas), busier Fridays and
Saturdays, and bookings made 1-60 days before the visit. Same seed -> same data.

catalog.py uses these site, guide and visitor IDs in every store. It adds three
more graph sites and preserves independent fixture IDs in separate namespaces.
"""

import datetime as dt
import random
import uuid

# id, name, city, popularity weight
SITES = [
    ("s01", "Church of the Nativity", "Bethlehem", 10),
    ("s02", "Hisham's Palace", "Jericho", 6),
    ("s03", "Tell es-Sultan (Ancient Jericho)", "Jericho", 5),
    ("s04", "Sebastia Archaeological Site", "Nablus", 4),
    ("s05", "Nablus Old City", "Nablus", 7),
    ("s06", "Hebron Old City", "Hebron", 6),
    ("s07", "Battir Terraces", "Bethlehem", 4),
    ("s08", "Herodium", "Bethlehem", 5),
    ("s09", "Mar Saba Monastery", "Bethlehem", 3),
    ("s10", "Monastery of the Temptation", "Jericho", 4),
    ("s11", "Ramallah Old Town", "Ramallah", 3),
    ("s12", "Burqin Church", "Jenin", 2),
]

# guide id -> (name, site ids covered)
GUIDES = {
    "g01": ("Khaled Odeh", ["s01", "s07", "s08"]),
    "g02": ("Layla Abu Salem", ["s01", "s09", "s08"]),
    "g03": ("Omar Haddad", ["s02", "s03", "s10"]),
    "g04": ("Rana Zeidan", ["s02", "s03", "s11"]),
    "g05": ("Yousef Karam", ["s04", "s05", "s12"]),
    "g06": ("Nour Shehadeh", ["s05", "s04", "s11"]),
    "g07": ("Sami Qawasmi", ["s06", "s07"]),
    "g08": ("Huda Jaber", ["s06", "s01", "s09"]),
}

SITE_NAMES = {s[0]: s[1] for s in SITES}
SITE_CITY = {s[0]: s[2] for s in SITES}
GUIDE_NAMES = {g: v[0] for g, v in GUIDES.items()}

# Seasonality: spring and autumn pilgrimage/tourism peaks, Christmas bump, hot summer dip.
MONTH_WEIGHT = {
    1: 0.6,
    2: 0.7,
    3: 1.1,
    4: 1.4,
    5: 1.3,
    6: 0.8,
    7: 0.7,
    8: 0.7,
    9: 0.9,
    10: 1.4,
    11: 1.2,
    12: 1.0,
}
# Monday=0 ... Sunday=6. Friday/Saturday are the busiest days.
DOW_WEIGHT = {0: 0.8, 1: 0.8, 2: 0.9, 3: 1.0, 4: 1.3, 5: 1.5, 6: 1.0}
RATING_WEIGHTS = [2, 4, 12, 34, 48]  # ratings 1..5, skewed high like real reviews


def generate(
    seed=42, start=dt.date(2025, 1, 1), end=dt.date(2026, 11, 30), base=8.5, n_visitors=300
):
    """Return (visits, ratings).

    visits:  list of dicts (visit_id, site_id, visitor_id, guide_id, booking_id,
             visit_ts, lead_days)
    ratings: list of (kind, entity_id, rating) with kind in {'site', 'guide'}
    """
    rng = random.Random(seed)
    site_ids = [s[0] for s in SITES]
    weights = [s[3] for s in SITES]
    guides_by_site = {sid: [g for g, (_, cov) in GUIDES.items() if sid in cov] for sid in site_ids}

    visits, ratings = [], []
    n_booking = 0
    day = start
    while day <= end:
        mean = base * MONTH_WEIGHT[day.month] * DOW_WEIGHT[day.weekday()]
        count = max(0, round(rng.gauss(mean, mean**0.5)))
        for _ in range(count):
            n_booking += 1
            site = rng.choices(site_ids, weights)[0]
            candidates = guides_by_site[site]
            guide = rng.choice(candidates) if candidates and rng.random() < 0.7 else None
            lead = min(60, int(rng.expovariate(1 / 12)) + 1)
            ts = dt.datetime.combine(day, dt.time(rng.randint(8, 17), rng.choice([0, 15, 30, 45])))
            visits.append(
                {
                    "visit_id": uuid.UUID(int=rng.getrandbits(128), version=4),
                    "site_id": site,
                    "visitor_id": f"v{rng.randint(1, n_visitors):04d}",
                    "guide_id": guide,
                    "booking_id": f"b{n_booking:05d}",
                    "visit_ts": ts,
                    "lead_days": lead,
                }
            )
            if rng.random() < 0.6:
                ratings.append(("site", site, rng.choices([1, 2, 3, 4, 5], RATING_WEIGHTS)[0]))
                if guide and rng.random() < 0.8:
                    ratings.append(
                        ("guide", guide, rng.choices([1, 2, 3, 4, 5], RATING_WEIGHTS)[0])
                    )
        day += dt.timedelta(days=1)
    return visits, ratings
