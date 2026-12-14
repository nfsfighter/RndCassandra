"""
queries/common.py
=================
Shared helpers for the query library.

  week_bucket / buckets_between : same ISO-week bucketing the writer uses, so a
                                  query always knows which partitions to read.
  alert_hour                    : same hour-of-week key the writer uses.
  prepared                      : prepare each CQL string once per process.
  read_device_window            : the partition-aware range read that Q1, Q4
                                  build on.
  benchmark                     : latency harness (p50 / p99 / max).
"""

import math
import statistics
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List

_PREPARED: Dict[str, object] = {}


def connect():
    """Shared session from the ingestion layer (imported lazily)."""
    from ingestion.cassandra_client import get_session
    return get_session()


def prepared(session, cql: str):
    """Prepare each CQL string once per process and reuse it."""
    stmt = _PREPARED.get(cql)
    if stmt is None:
        stmt = session.prepare(cql)
        _PREPARED[cql] = stmt
    return stmt


def utc(dt: datetime) -> datetime:
    """The driver returns naive UTC datetimes; make them timezone-aware."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def week_bucket(ts: datetime) -> str:
    """ISO 8601 week, e.g. '2026-W45'. Must match simulator/generator.py."""
    return ts.strftime("%G-W%V")


def buckets_between(start: datetime, end: datetime) -> List[str]:
    """Distinct ISO-week buckets covering [start, end], newest first.

    Partitions are (device_id, week_bucket), so a window that crosses a
    Sunday/Monday boundary needs one read per bucket.
    """
    found = []
    cur = start
    while cur <= end:
        b = week_bucket(cur)
        if b not in found:
            found.append(b)
        cur += timedelta(days=1)
    last = week_bucket(end)
    if last not in found:
        found.append(last)
    return sorted(found, reverse=True)


def alert_hour(ts: datetime) -> str:
    """YYYY-Www-HHH (ISO week + hour-of-week 000-167). Must match writer.py."""
    iso_year, iso_week, iso_dow = ts.isocalendar()
    return f"{iso_year}-W{iso_week:02d}-{(iso_dow - 1) * 24 + ts.hour:03d}"


_WINDOW_CQL = """
    SELECT reading_ts, pressure_psi, temp_c, flow_rate_bpd, anomaly_flag
    FROM sensor_readings_by_device
    WHERE device_id = ? AND week_bucket = ?
      AND reading_ts >= ? AND reading_ts <= ?
"""


def read_device_window(session, device_id: str, start: datetime, end: datetime) -> list:
    """All readings for one device in [start, end], newest first.

    One single-partition read per week bucket. Within a partition the rows are
    stored newest-first (CLUSTERING ORDER BY reading_ts DESC), and buckets are
    visited newest-first, so the combined result is newest-first as well.
    """
    stmt = prepared(session, _WINDOW_CQL)
    rows: list = []
    for bucket in buckets_between(start, end):
        rows.extend(session.execute(stmt, (device_id, bucket, start, end)))
    return rows


def benchmark(fn: Callable[[], object], runs: int = 100, warmup: int = 5) -> Dict[str, float]:
    """Time fn() `runs` times after `warmup` throwaway calls. Milliseconds."""
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    samples.sort()
    n = len(samples)
    return {
        "p50_ms": statistics.median(samples),
        "p99_ms": samples[min(n - 1, math.ceil(0.99 * n) - 1)],
        "max_ms": samples[-1],
        "runs": n,
    }
