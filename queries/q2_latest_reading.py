"""
queries/q2_latest_reading.py
============================
Business question : "What is well WH-LK-001's current status?"
Access pattern    : single-partition read with LIMIT 1.

Why it is fast
--------------
The table is CLUSTERING ORDER BY (reading_ts DESC), so the newest row is the
first row of the partition. LIMIT 1 reads one row and stops, however large the
partition is. If the current week bucket is empty (just after Monday 00:00 UTC),
the function falls back to the previous bucket.
"""

from datetime import datetime, timedelta, timezone

from queries.common import prepared, week_bucket

CQL = """
    SELECT reading_ts, pressure_psi, temp_c, flow_rate_bpd, anomaly_flag
    FROM sensor_readings_by_device
    WHERE device_id = ? AND week_bucket = ?
    LIMIT 1
"""


def latest_reading(session, device_id: str, now: datetime = None, max_weeks_back: int = 4):
    now = now or datetime.now(timezone.utc)
    stmt = prepared(session, CQL)
    for back in range(max_weeks_back + 1):
        row = session.execute(stmt, (device_id, week_bucket(now - timedelta(weeks=back)))).one()
        if row is not None:
            return row
    return None
