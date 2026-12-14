"""
dashboards/print_queries.py
===========================
Prints the Grafana time range and the three panel queries for the loaded
dataset, so nothing has to be typed by hand.

Why: the tables are keyed by (device, ISO week) and (site, hour-of-week), so
every panel query must list the exact week buckets and hour keys that cover the
dashboard's time range. This script works them out from the newest reading.

Usage (project root, venv active):
    python dashboards/print_queries.py
    python dashboards/print_queries.py --hours 24 --devices WH-LK-001 WH-LK-002
"""

import argparse
import pathlib
import sys
from datetime import timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from queries.common import alert_hour, buckets_between, connect, utc
from queries.q2_latest_reading import latest_reading

SITES = ["Lekhwair", "Yibal", "Marmul"]


def _in_list(values):
    return ", ".join(f"'{v}'" for v in values)


def build_queries(as_of, devices, hours=24):
    start = as_of - timedelta(hours=hours)
    buckets = buckets_between(start, as_of)
    hour_keys = sorted({alert_hour(as_of - timedelta(hours=i)) for i in range(hours + 1)})

    panel1 = f"""SELECT device_id, reading_ts, CAST(pressure_psi AS double) AS pressure_psi
FROM oilfield_ks.sensor_readings_by_device
WHERE device_id IN ({_in_list(devices)})
  AND week_bucket IN ({_in_list(buckets)})
  AND reading_ts > $__timeFrom AND reading_ts < $__timeTo"""

    panel2 = f"""SELECT site_id, alert_hour, severity, device_id, CAST(alert_count AS bigint) AS alert_count
FROM oilfield_ks.alert_summary_by_site
WHERE site_id IN ({_in_list(SITES)})
  AND alert_hour IN ({_in_list(hour_keys)})"""

    panel3 = f"""SELECT device_id,
       CAST(pressure_psi AS double) AS pressure_psi,
       CAST(temp_c AS double) AS temp_c,
       CAST(flow_rate_bpd AS double) AS flow_rate_bpd
FROM oilfield_ks.sensor_readings_by_device
WHERE device_id = '{devices[0]}' AND week_bucket = '{buckets[0]}'
LIMIT 1"""
    return {"start": start, "end": as_of, "panel1": panel1, "panel2": panel2, "panel3": panel3}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--devices", nargs="+", default=["WH-LK-001", "WH-LK-002", "WH-LK-003"])
    args = ap.parse_args()

    session = connect()
    newest = latest_reading(session, args.devices[0], max_weeks_back=13)
    if newest is None:
        sys.exit(f"No readings found for {args.devices[0]}. Load data first.")
    q = build_queries(utc(newest.reading_ts), args.devices, args.hours)

    print("\n=== Time range: set an ABSOLUTE range, dashboard timezone = UTC ===")
    print(f"From: {q['start']:%Y-%m-%d %H:%M:%S}")
    print(f"To:   {q['end']:%Y-%m-%d %H:%M:%S}")
    for name, title in (("panel1", "PANEL 1  Pressure time series (Time series)"),
                        ("panel2", "PANEL 2  Alerts by site (Table / Bar chart)"),
                        ("panel3", "PANEL 3  Current status of one well (Stat)")):
        print(f"\n=== {title} ===\n{q[name]}")
    print()
    try:
        from ingestion.cassandra_client import shutdown
        shutdown()
    except Exception:                      # noqa: BLE001
        pass


if __name__ == "__main__":
    main()
