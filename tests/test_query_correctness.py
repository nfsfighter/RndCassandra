"""
T8 - Query correctness (success criterion 3)

Every query in the library is checked against ground truth obtained a different
way, so a fast query that returns the wrong answer cannot pass.

Most important: Q3 (counter table) must equal an independent count of anomalous
raw readings, which proves the write-time aggregation is correct and was not
double counted.
"""

from datetime import timedelta

import pytest

from queries.common import buckets_between, utc
from queries.q1_device_last_24h import device_last_24h
from queries.q2_latest_reading import latest_reading
from queries.q3_site_alerts import site_alerts
from queries.q4_device_7d_summary import device_7d_summary
from queries.q5_anomaly_scan import anomaly_scan
from simulator.devices import DEVICES, DEVICE_MAP

CRITICAL = {"pressure_high", "pressure_low"}


def _raw(session, device_id, start, end):
    """Independent read with plain CQL (not the query library's statements)."""
    out = []
    for bucket in buckets_between(start, end):
        out.extend(session.execute(
            "SELECT reading_ts, anomaly_flag, anomaly_type FROM sensor_readings_by_device "
            "WHERE device_id = %s AND week_bucket = %s AND reading_ts >= %s AND reading_ts <= %s",
            (device_id, bucket, start, end),
        ))
    return out


@pytest.fixture(scope="module")
def true_latest(session, partitions, cfg):
    """Newest timestamp of the test device, found with max() on each partition."""
    best = None
    for bucket in partitions[cfg.test_device]:
        newest = session.execute(
            "SELECT max(reading_ts) FROM sensor_readings_by_device WHERE device_id = %s AND week_bucket = %s",
            (cfg.test_device, bucket),
        ).one()[0]
        best = newest if best is None else max(best, newest)
    return utc(best)


def test_t8_q1_last_24h(session, cfg, true_latest):
    rows = device_last_24h(session, cfg.test_device, true_latest, 24)
    times = [utc(r.reading_ts) for r in rows]
    assert 8630 <= len(rows) <= 8650, f"{len(rows)} rows (expected about 8,641)"
    assert times == sorted(times, reverse=True)
    assert times[0] == true_latest
    assert times[-1] >= true_latest - timedelta(hours=24)


def test_t8_q1b_last_1h(session, cfg, true_latest):
    rows = device_last_24h(session, cfg.test_device, true_latest, 1)
    assert 355 <= len(rows) <= 365, f"{len(rows)} rows (expected about 361)"


def test_t8_q2_returns_the_true_latest_reading(session, cfg, true_latest):
    row = latest_reading(session, cfg.test_device, now=true_latest)
    assert utc(row.reading_ts) == true_latest


def test_t8_q2_falls_back_to_earlier_week_buckets(session, cfg, true_latest):
    row = latest_reading(session, cfg.test_device, now=true_latest + timedelta(weeks=2))
    assert row is not None and utc(row.reading_ts) == true_latest


def test_t8_q3_counters_equal_raw_anomaly_counts(session, cfg, true_latest):
    hours = 6
    result = site_alerts(session, cfg.test_site, true_latest, hours)

    # Counters are keyed by whole clock hours, so the raw window starts on the hour.
    start = (true_latest - timedelta(hours=hours - 1)).replace(minute=0, second=0, microsecond=0)
    raw_by_device, raw_by_severity = {}, {}
    for dev in (d.device_id for d in DEVICES if d.site_id == cfg.test_site):
        for r in _raw(session, dev, start, true_latest):
            if r.anomaly_flag:
                raw_by_device[dev] = raw_by_device.get(dev, 0) + 1
                sev = "critical" if r.anomaly_type in CRITICAL else "warning"
                raw_by_severity[sev] = raw_by_severity.get(sev, 0) + 1

    raw_total = sum(raw_by_device.values())
    assert raw_total > 0, "no anomalies in the window, so this test would be vacuous"
    assert result["total_alerts"] == raw_total
    assert result["by_device"] == raw_by_device
    assert result["by_severity"] == raw_by_severity


def test_t8_q4_summary_reconciles_with_raw_rows(session, cfg, true_latest, device_counts):
    result = device_7d_summary(session, cfg.test_device, true_latest, cfg.days)
    dev = DEVICE_MAP[cfg.test_device]
    assert result["rows_read"] == device_counts[cfg.test_device]
    assert sum(d["readings"] for d in result["days"]) == result["rows_read"]
    for day in result["days"]:
        assert dev.pressure_low < day["avg_pressure_psi"] < dev.pressure_high, day


def test_t8_q5_returns_only_anomalies_and_matches_raw(session, cfg, true_latest):
    rows = anomaly_scan(session, cfg.test_device, true_latest, 24)
    raw = [r for r in _raw(session, cfg.test_device, true_latest - timedelta(hours=24), true_latest) if r.anomaly_flag]
    assert raw, "no anomalies in the window, so this test would be vacuous"
    assert all(r.anomaly_type is not None for r in rows)
    assert {utc(r.reading_ts) for r in rows} == {utc(r.reading_ts) for r in raw}


def test_t8_q5b_7_day_scan_matches_q4_anomaly_total(session, cfg, true_latest):
    scan = anomaly_scan(session, cfg.test_device, true_latest, cfg.days * 24)
    summary = device_7d_summary(session, cfg.test_device, true_latest, cfg.days)
    assert len(scan) == sum(d["anomalies"] for d in summary["days"])
