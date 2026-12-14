"""
T2 - Data quality (success criterion 1)

Samples the newest 2,000 rows of every partition (about 80,000 rows) and checks:
no nulls, plausible value ranges, anomaly flag and type consistent with the
device thresholds, site/operator denormalisation, week_bucket matching the
timestamp, newest-first storage order, and a sensible anomaly rate.
"""

import pytest

from simulator.devices import DEVICE_MAP
from tests.checks import describe, quality_violations
from queries.common import utc


@pytest.fixture(scope="module")
def sample(session, partitions):
    stmt = session.prepare("""
        SELECT device_id, week_bucket, reading_ts, pressure_psi, temp_c, flow_rate_bpd,
               anomaly_flag, anomaly_type, site_id, operator
        FROM sensor_readings_by_device
        WHERE device_id = ? AND week_bucket = ?
        LIMIT 2000
    """)
    groups = []
    for dev, buckets in partitions.items():
        for bucket in buckets:
            groups.append(((dev, bucket), list(session.execute(stmt, (dev, bucket)))))
    return groups


def test_t2_sample_is_not_empty(sample):
    assert sum(len(rows) for _, rows in sample) > 10_000


def test_t2_no_rule_violations(sample):
    rows = [r for _, group in sample for r in group]
    violations = quality_violations(rows, DEVICE_MAP)
    assert not violations, describe(violations)


def test_t2_rows_are_stored_newest_first(sample):
    for key, rows in sample:
        times = [utc(r.reading_ts) for r in rows]
        assert times == sorted(times, reverse=True), f"partition {key} is not newest-first"


def test_t2_anomaly_rate_is_realistic(sample):
    rows = [r for _, group in sample for r in group]
    rate = sum(1 for r in rows if r.anomaly_flag) / len(rows)
    assert 0.001 < rate < 0.05, (
        f"anomaly rate {rate:.4%} outside 0.1%-5%. Near 0 usually means the generator "
        "fix (ANOMALY_SCALE) was not applied before the load."
    )
