"""
queries/q5_anomaly_scan.py
==========================
Business question : "List the anomalous readings for well WH-LK-001."
Access pattern    : single-partition read with a filter on a regular column
                    (anomaly_flag). Needs ALLOW FILTERING.

Why ALLOW FILTERING is acceptable here, and only here
-----------------------------------------------------
anomaly_flag is not part of the primary key, so Cassandra must read each row in
the requested slice and discard the ones that do not match. That is only safe
because the partition key (device_id, week_bucket) and a time range bound how
much it reads. The same filter WITHOUT a partition key would scan the whole
cluster, which is the textbook Cassandra anti-pattern.

Cost grows with the rows scanned, not the rows returned: a 24-hour window scans
about 8,640 rows and returns a few dozen. The benchmark runs the 24-hour and
7-day windows side by side to show this.

Note: Cassandra 4.1 has no SAI index (that arrives in 5.0), so there is no index
to push this filter into on our version.
"""

from datetime import datetime, timedelta, timezone

from queries.common import buckets_between, prepared

CQL = """
    SELECT reading_ts, pressure_psi, temp_c, flow_rate_bpd, anomaly_type
    FROM sensor_readings_by_device
    WHERE device_id = ? AND week_bucket = ?
      AND reading_ts >= ? AND reading_ts <= ?
      AND anomaly_flag = true
    ALLOW FILTERING
"""


def anomaly_scan(session, device_id: str, end: datetime = None, hours: int = 24) -> list:
    end = end or datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    stmt = prepared(session, CQL)
    rows: list = []
    for bucket in buckets_between(start, end):
        rows.extend(session.execute(stmt, (device_id, bucket, start, end)))
    return rows
