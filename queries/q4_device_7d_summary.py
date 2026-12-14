"""
queries/q4_device_7d_summary.py
===============================
Business question : "Give me daily pressure statistics for well WH-LK-001 over
                     the last 7 days."
Access pattern    : range read across TWO partitions (week 44 and week 45),
                    aggregated in Python.

What this query is for
----------------------
Cassandra has no GROUP BY engine for this kind of rollup, so the 7-day window is
read in full (about 60,000 rows) and grouped by day in Python. It is the honest
cost of a long-range aggregation on a raw-readings table, and the benchmark
shows it is much slower than Q1-Q3.

The Cassandra answer is the same one used for alerts: if a dashboard needs daily
or hourly statistics often, write them into a rollup table at ingest time and
read a few rows instead. Keep this query as the "before" measurement.
"""

from datetime import datetime, timedelta, timezone

from queries.common import read_device_window


def device_7d_summary(session, device_id: str, end: datetime = None, days: int = 7) -> dict:
    end = end or datetime.now(timezone.utc)
    rows = read_device_window(session, device_id, end - timedelta(days=days), end)

    per_day: dict = {}
    for r in rows:
        day = r.reading_ts.date()                      # driver returns naive UTC
        p = float(r.pressure_psi)
        d = per_day.setdefault(day, {"n": 0, "sum_p": 0.0, "max_p": 0.0, "anoms": 0})
        d["n"] += 1
        d["sum_p"] += p
        d["max_p"] = max(d["max_p"], p)
        d["anoms"] += 1 if r.anomaly_flag else 0

    return {
        "device_id": device_id,
        "rows_read": len(rows),
        "days": [
            {
                "day": str(day),
                "readings": d["n"],
                "avg_pressure_psi": round(d["sum_p"] / d["n"], 1),
                "max_pressure_psi": d["max_p"],
                "anomalies": d["anoms"],
            }
            for day, d in sorted(per_day.items())
        ],
    }
