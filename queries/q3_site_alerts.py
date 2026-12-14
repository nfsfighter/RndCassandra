"""
queries/q3_site_alerts.py
=========================
Business question : "How many alerts has the Lekhwair field raised in the last
                     6 hours, by severity and by well?"
Access pattern    : read of a handful of small partitions from the
                    pre-aggregated counter table.

Why this table exists
---------------------
Answering this from sensor_readings_by_device would mean reading every well of
the site and counting anomalies in Python. Instead, writer.py increments a
counter in alert_summary_by_site whenever an anomalous reading is written, so
the aggregation work happens on the write path. The read here touches one tiny
partition per hour (site_id, alert_hour) and does no scanning.
"""

from datetime import datetime, timedelta, timezone

from queries.common import alert_hour, prepared

CQL = """
    SELECT alert_hour, severity, device_id, alert_count
    FROM alert_summary_by_site
    WHERE site_id = ? AND alert_hour IN ?
"""


def site_alerts(session, site_id: str, end: datetime = None, hours: int = 6) -> dict:
    end = end or datetime.now(timezone.utc)
    hour_keys = [alert_hour(end - timedelta(hours=i)) for i in range(hours)]
    rows = list(session.execute(prepared(session, CQL), (site_id, hour_keys)))

    by_severity: dict = {}
    by_device: dict = {}
    for r in rows:
        by_severity[r.severity] = by_severity.get(r.severity, 0) + r.alert_count
        by_device[r.device_id] = by_device.get(r.device_id, 0) + r.alert_count

    return {
        "site": site_id,
        "hours": hours,
        "total_alerts": sum(by_severity.values()),
        "by_severity": by_severity,
        "by_device": dict(sorted(by_device.items(), key=lambda kv: -kv[1])),
        "rows_read": len(rows),
    }
