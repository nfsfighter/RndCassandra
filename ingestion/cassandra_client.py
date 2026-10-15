"""
ingestion/cassandra_client.py
=============================
Shared Cassandra connection and prepared statements.
Created once per process — reused by all write operations.
"""

import os
from cassandra.cluster import Cluster, Session
from cassandra.policies import ExponentialReconnectionPolicy, RoundRobinPolicy
from dotenv import load_dotenv

load_dotenv()

HOSTS    = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
PORT     = int(os.getenv("CASSANDRA_PORT", "9042"))
KEYSPACE = os.getenv("CASS_KEYSPACE", "oilfield_ks")

_cluster = None
_session = None


def get_session() -> Session:
    """Return shared session, creating it once on first call."""
    global _cluster, _session
    if _session is None:
        _cluster = Cluster(
            contact_points=HOSTS,
            port=PORT,
            load_balancing_policy=RoundRobinPolicy(),
            reconnection_policy=ExponentialReconnectionPolicy(1.0, 60.0),
            executor_threads=4,
        )
        _session = _cluster.connect(KEYSPACE)
        _session.default_timeout = 30.0
    return _session


def shutdown():
    global _cluster, _session
    if _cluster:
        _cluster.shutdown()
        _cluster = None
        _session = None


def prepare_statements(session: Session) -> dict:
    """
    Compile INSERT statements once at startup.
    Prepared statements avoid re-parsing CQL on every row —
    critical for sustaining 500-1000 rows/sec throughput.
    """
    return {
        "insert_reading": session.prepare("""
            INSERT INTO sensor_readings_by_device (
                device_id, week_bucket, reading_ts,
                pressure_psi, temp_c, flow_rate_bpd,
                anomaly_flag, anomaly_type, site_id, operator
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """),

        "upsert_alert": session.prepare("""
            UPDATE alert_summary_by_site
            SET
                alert_count      = alert_count + 1,
                max_pressure_psi = ?,
                avg_temp_c       = ?,
                min_flow_bpd     = ?
            WHERE
                site_id    = ?
            AND alert_hour = ?
            AND severity   = ?
            AND device_id  = ?
        """),
    }
