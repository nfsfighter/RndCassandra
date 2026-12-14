"""
queries/q1_device_last_24h.py
=============================
Business question : "Show me well WH-LK-001's readings for the last 24 hours."
Access pattern    : single-partition range read (two partitions when the window
                    crosses a Sunday/Monday week boundary).

Why it is fast
--------------
  * The partition key (device_id, week_bucket) is fully specified, so Cassandra
    goes straight to the replica that owns the partition. No scan, no
    coordination across the cluster.
  * reading_ts is the clustering column, so the time range is a slice of rows
    that are already sorted on disk.
  * Latency depends on how many rows come back (about 8,640 for 24 hours), not
    on how many rows are in the table.
"""

from datetime import datetime, timedelta, timezone

from queries.common import read_device_window


def device_last_24h(session, device_id: str, end: datetime = None, hours: int = 24) -> list:
    end = end or datetime.now(timezone.utc)
    return read_device_window(session, device_id, end - timedelta(hours=hours), end)
