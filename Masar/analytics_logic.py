"""Pure helper functions (no database access) so they can be unit-tested.

Cassandra cannot sort or aggregate across partitions, so ranking, averaging and
seasonal grouping are done here, in the application, on small pre-aggregated rows.
"""

import calendar
import datetime as dt
from collections import defaultdict

SEASONS = {
    12: "Winter",
    1: "Winter",
    2: "Winter",
    3: "Spring",
    4: "Spring",
    5: "Spring",
    6: "Summer",
    7: "Summer",
    8: "Summer",
    9: "Autumn",
    10: "Autumn",
    11: "Autumn",
}


def year_month(d):
    """date/datetime -> 'YYYY-MM' (the time bucket used in partition keys)."""
    return f"{d.year:04d}-{d.month:02d}"


def to_date(x):
    """Cassandra's util.Date and datetime both expose .date(); plain date does not."""
    return x.date() if hasattr(x, "date") else x


def months_between(start, end):
    """('2025-11', '2026-02') -> ['2025-11', '2025-12', '2026-01', '2026-02']."""
    y, m = map(int, start.split("-"))
    y2, m2 = map(int, end.split("-"))
    out = []
    while (y, m) <= (y2, m2):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def rank_top(counts, limit=5):
    """dict {key: value} -> [(key, value)] sorted by value desc, then key."""
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]


def safe_avg(total, n, digits=2):
    return round(total / n, digits) if n else None


def aggregate_by_calendar_month(rows):
    """Peak-season analysis.

    rows: iterable of (year, month, visits).
    Returns a list sorted by average monthly visits (desc). We average per year
    that has data, so a partial year (e.g. 2026 up to November) does not unfairly
    penalise the months it does not cover.
    """
    total = defaultdict(int)
    years = defaultdict(set)
    for year, month, visits in rows:
        total[month] += visits
        years[month].add(year)
    grand = sum(total[m] / len(years[m]) for m in total) or 1
    result = []
    for m in total:
        avg = total[m] / len(years[m])
        result.append(
            {
                "month": m,
                "name": calendar.month_name[m],
                "season": SEASONS[m],
                "avg_visits": round(avg, 1),
                "share_pct": round(100 * avg / grand, 1),
            }
        )
    result.sort(key=lambda r: (-r["avg_visits"], r["month"]))
    return result


def top_days(daily, limit=5):
    """daily: {date: visits} -> [(date, visits)] busiest first."""
    return sorted(daily.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]


def weekday_averages(daily):
    """Average visits per day for each weekday, busiest first."""
    total = defaultdict(int)
    count = defaultdict(int)
    for d, v in daily.items():
        total[d.weekday()] += v
        count[d.weekday()] += 1
    out = [
        {"weekday": calendar.day_name[w], "avg_visits": round(total[w] / count[w], 1)}
        for w in total
    ]
    out.sort(key=lambda r: -r["avg_visits"])
    return out
