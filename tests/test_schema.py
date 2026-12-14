"""
T4 - Schema conformance, and T7 - TTL active  (success criterion 2)

Reads the live definitions from system_schema and compares them with the design
documented in schema/*.cql, so any drift between the DDL files and the database
is caught.
"""

import pytest

TTL_90_DAYS = 7_776_000
SENSOR = "sensor_readings_by_device"
ALERTS = "alert_summary_by_site"


def _columns(session, keyspace, table):
    rows = session.execute(
        "SELECT column_name, kind, position, clustering_order, type "
        "FROM system_schema.columns WHERE keyspace_name = %s AND table_name = %s",
        (keyspace, table),
    )
    return {r.column_name: r for r in rows}


def _table_options(session, keyspace, table):
    return session.execute(
        "SELECT compaction, default_time_to_live FROM system_schema.tables "
        "WHERE keyspace_name = %s AND table_name = %s",
        (keyspace, table),
    ).one()


def _key(cols, kind):
    return [c.column_name for c in sorted((c for c in cols.values() if c.kind == kind), key=lambda c: c.position)]


def test_t4_keyspace_uses_network_topology_strategy(session, cfg):
    row = session.execute(
        "SELECT replication FROM system_schema.keyspaces WHERE keyspace_name = %s", (cfg.keyspace,)
    ).one()
    assert row is not None, f"keyspace {cfg.keyspace} not found"
    repl = dict(row.replication)
    assert repl["class"].endswith("NetworkTopologyStrategy")
    assert all(int(v) >= 1 for k, v in repl.items() if k != "class")


def test_t4_sensor_table_key_design(session, cfg):
    cols = _columns(session, cfg.keyspace, SENSOR)
    assert _key(cols, "partition_key") == ["device_id", "week_bucket"]
    assert _key(cols, "clustering") == ["reading_ts"]
    assert cols["reading_ts"].clustering_order == "desc"


def test_t4_sensor_table_column_types(session, cfg):
    cols = _columns(session, cfg.keyspace, SENSOR)
    expected = {
        "device_id": "text", "week_bucket": "text", "reading_ts": "timestamp",
        "pressure_psi": "decimal", "temp_c": "decimal", "flow_rate_bpd": "decimal",
        "anomaly_flag": "boolean", "anomaly_type": "text", "site_id": "text", "operator": "text",
    }
    actual = {name: c.type for name, c in cols.items()}
    assert actual == expected


def test_t4_sensor_table_uses_twcs_with_7_day_windows(session, cfg):
    opts = _table_options(session, cfg.keyspace, SENSOR)
    compaction = dict(opts.compaction)
    assert compaction["class"].endswith("TimeWindowCompactionStrategy")
    assert compaction["compaction_window_unit"] == "DAYS"
    assert compaction["compaction_window_size"] == "7"


def test_t4_sensor_table_default_ttl_is_90_days(session, cfg):
    assert _table_options(session, cfg.keyspace, SENSOR).default_time_to_live == TTL_90_DAYS


def test_t4_alert_table_is_a_counter_table(session, cfg):
    cols = _columns(session, cfg.keyspace, ALERTS)
    assert _key(cols, "partition_key") == ["site_id", "alert_hour"]
    assert _key(cols, "clustering") == ["severity", "device_id"]
    assert cols["severity"].clustering_order == "desc"
    assert cols["alert_count"].type == "counter"
    assert set(cols) == {"site_id", "alert_hour", "severity", "device_id", "alert_count"}


def test_t7_ttl_is_applied_to_stored_rows(session, partitions):
    device = next(iter(partitions))
    bucket = max(partitions[device])
    row = session.execute(
        "SELECT TTL(pressure_psi) AS ttl_left FROM sensor_readings_by_device "
        "WHERE device_id = %s AND week_bucket = %s LIMIT 1",
        (device, bucket),
    ).one()
    assert row.ttl_left is not None, "row has no TTL, so it would never expire"
    assert 0 < row.ttl_left <= TTL_90_DAYS, f"remaining TTL = {row.ttl_left}s"
