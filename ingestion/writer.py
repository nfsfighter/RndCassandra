"""
ingestion/writer.py
===================
Executes concurrent Cassandra writes using execute_concurrent_with_args.

Why concurrent writes matter
-----------------------------
A simple for-loop of session.execute() sends one request at a time.
execute_concurrent_with_args keeps `concurrency` requests in-flight
simultaneously — fully utilising Cassandra's CPU and network.
At concurrency=50 on a single node: 500-1000 rows/sec sustained.

Write-time aggregation
----------------------
For every anomalous row, writer.py also upserts alert_summary_by_site.
This is the key Cassandra pattern: aggregate on the write path so
dashboard queries hit one partition instead of scanning all devices.
"""

import time
from decimal import Decimal
from typing import List, Dict, Any
from cassandra.concurrent import execute_concurrent_with_args
from ingestion.cassandra_client import get_session, prepare_statements, shutdown


def _alert_hour(ts) -> str:
    """YYYY-Www-HHH: ISO week + hour-of-week (0-167)."""
    iso_year, iso_week, iso_dow = ts.isocalendar()
    return f"{iso_year}-W{iso_week:02d}-{(iso_dow - 1) * 24 + ts.hour:03d}"


def _severity(anomaly_type: str) -> str:
    return "critical" if anomaly_type in {"pressure_high", "pressure_low"} else "warning"


def _dec(value) -> Decimal:
    """Convert via str so 2812.34 stays 2812.34 (not a long binary float)."""
    return Decimal(str(value))


class Writer:

    def __init__(self):
        self._session     = get_session()
        self._stmts       = prepare_statements(self._session)
        self.total_rows   = 0
        self.total_errors = 0

    def write_batch(self, rows: List[Dict[str, Any]], concurrency: int = 50):
        # 1. Primary readings insert
        params = [
            (
                r["device_id"], r["week_bucket"], r["reading_ts"],
                _dec(r["pressure_psi"]), _dec(r["temp_c"]), _dec(r["flow_rate_bpd"]),
                r["anomaly_flag"], r["anomaly_type"],
                r["site_id"], r["operator"],
            )
            for r in rows
        ]

        results = execute_concurrent_with_args(
            self._session, self._stmts["insert_reading"],
            params, concurrency=concurrency, raise_on_first_error=False,
        )
        errors = [res for ok, res in results if not ok]
        self.total_rows   += len(rows) - len(errors)
        self.total_errors += len(errors)
        if errors:
            print(f"  ⚠  {len(errors)} errors in batch of {len(rows)}: {errors[0]}")

        # 2. Alert counter increment, anomalous rows only
        alert_rows = [r for r in rows if r["anomaly_flag"]]
        if not alert_rows:
            return

        alert_params = [
            (
                r["site_id"], _alert_hour(r["reading_ts"]),
                _severity(r["anomaly_type"]), r["device_id"],
            )
            for r in alert_rows
        ]

        execute_concurrent_with_args(
            self._session, self._stmts["upsert_alert"],
            alert_params, concurrency=concurrency, raise_on_first_error=False,
        )

    def close(self):
        print(f"\n  Rows written : {self.total_rows:,}")
        print(f"  Errors       : {self.total_errors:,}")
        shutdown()