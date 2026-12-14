"""
tests/conftest.py
=================
Shared fixtures. All tests read the live Cassandra dataset, so they are skipped
(not failed) when the container is not reachable.

Assumption: the dataset is ONE clean bulk load (truncate both tables, then
`python -m simulator.run_simulator --mode bulk --days 7`). Override with the
EXPECTED_DAYS, TEST_DEVICE and TEST_SITE environment variables if you load
something different.

Run from the project root:   python -m pytest
"""

import os
import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pytest
from dotenv import load_dotenv

load_dotenv()

READINGS_PER_DAY = 8640          # one reading per device every 10 seconds


@pytest.fixture(scope="session")
def cfg():
    days = int(os.getenv("EXPECTED_DAYS", "7"))
    return SimpleNamespace(
        keyspace=os.getenv("CASS_KEYSPACE", "oilfield_ks"),
        days=days,
        rows_per_device=days * READINGS_PER_DAY,
        test_device=os.getenv("TEST_DEVICE", "WH-LK-001"),
        test_site=os.getenv("TEST_SITE", "Lekhwair"),
    )


@pytest.fixture(scope="session")
def session():
    try:
        from ingestion.cassandra_client import get_session
        s = get_session()
    except Exception as exc:                      # noqa: BLE001
        pytest.skip(f"Cassandra not reachable ({type(exc).__name__}). "
                    "Start the container and load the data first.")
    s.default_timeout = 120.0
    yield s
    from ingestion.cassandra_client import shutdown
    shutdown()


@pytest.fixture(scope="session")
def partitions(session):
    """{device_id: [week_bucket, ...]} for every partition holding live data."""
    rows = session.execute("SELECT DISTINCT device_id, week_bucket FROM sensor_readings_by_device")
    found = {}
    for r in rows:
        if r.device_id.startswith("VERIFY"):      # leftover from verify_cluster.py
            continue
        found.setdefault(r.device_id, []).append(r.week_bucket)
    return {dev: sorted(buckets) for dev, buckets in found.items()}


@pytest.fixture(scope="session")
def device_counts(session, partitions):
    """{device_id: total rows across all of its week buckets}."""
    stmt = session.prepare(
        "SELECT count(*) FROM sensor_readings_by_device WHERE device_id = ? AND week_bucket = ?"
    )
    return {
        dev: sum(session.execute(stmt, (dev, b)).one()[0] for b in buckets)
        for dev, buckets in partitions.items()
    }
