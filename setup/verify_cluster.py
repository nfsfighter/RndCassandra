"""
setup/verify_cluster.py
=======================
Validates cluster health before running the simulator.
Checks: node status, keyspace, tables, write/read round-trip.

Usage
-----
  python setup/verify_cluster.py
"""

import os
import sys
from datetime import datetime, timezone
from cassandra.cluster import Cluster, NoHostAvailable
from dotenv import load_dotenv

load_dotenv()

HOSTS    = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
PORT     = int(os.getenv("CASSANDRA_PORT", "9042"))
KEYSPACE = os.getenv("CASS_KEYSPACE", "oilfield_ks")

EXPECTED_TABLES = [
    "sensor_readings_by_device",
    "alert_summary_by_site",
]

SEP = "  " + "─" * 48


def ok(msg):   print(f"  ✓  {msg}")
def fail(msg): print(f"  ✗  {msg}"); sys.exit(1)
def header(t): print(f"\n{SEP}\n  {t}\n{SEP}")


def main():
    print("\n  ══════════════════════════════════════════")
    print("    RndCassandra — Cluster Verify")
    print("  ══════════════════════════════════════════")

    try:
        cluster = Cluster(HOSTS, port=PORT)
        session = cluster.connect()
    except NoHostAvailable:
        fail(f"Cannot connect to {HOSTS[0]}:{PORT} — is docker compose up?")

    # 1 — Cluster identity
    header("1. Cluster identity")
    row = session.execute(
        "SELECT cluster_name, release_version, data_center FROM system.local"
    ).one()
    ok(f"Cluster  : {row.cluster_name}")
    ok(f"Version  : {row.release_version}")
    ok(f"DC       : {row.data_center}")

    # 2 — Node count
    header("2. Nodes")
    peers = list(session.execute("SELECT peer FROM system.peers"))
    ok(f"Total nodes : {1 + len(peers)} (expected 1 for local dev)")

    # 3 — Keyspace
    header("3. Keyspace")
    ks = session.execute(
        "SELECT keyspace_name, replication FROM system_schema.keyspaces "
        "WHERE keyspace_name = %s", (KEYSPACE,)
    ).one()
    if not ks:
        fail(f"Keyspace '{KEYSPACE}' not found — run setup/init_keyspace.py")
    ok(f"Keyspace    : {ks.keyspace_name}")
    ok(f"Replication : {dict(ks.replication)}")

    # 4 — Tables
    header("4. Tables")
    session.execute(f"USE {KEYSPACE}")
    for table in EXPECTED_TABLES:
        cols = list(session.execute(
            "SELECT column_name FROM system_schema.columns "
            "WHERE keyspace_name=%s AND table_name=%s",
            (KEYSPACE, table)
        ))
        if not cols:
            fail(f"Table '{table}' missing — run setup/init_keyspace.py")
        ok(f"{table} ({len(cols)} columns)")

    # 5 — Round-trip write / read
    header("5. Write / read round-trip")
    now       = datetime.now(timezone.utc)
    test_week = now.strftime("%Y-W%V-TEST")
    test_dev  = "VERIFY-001"

    session.execute(
        "INSERT INTO sensor_readings_by_device "
        "(device_id, week_bucket, reading_ts, pressure_psi, temp_c, "
        " flow_rate_bpd, anomaly_flag, site_id, operator) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (test_dev, test_week, now, 1234.5, 85.0, 500.0, False, "TEST", "PDO")
    )
    ok("Test row written")

    row = session.execute(
        "SELECT pressure_psi FROM sensor_readings_by_device "
        "WHERE device_id=%s AND week_bucket=%s LIMIT 1",
        (test_dev, test_week)
    ).one()

    if not row or float(row.pressure_psi) != 1234.5:
        fail("Read-back failed — unexpected value")
    ok(f"Test row read back — pressure_psi={row.pressure_psi}")

    session.execute(
        "DELETE FROM sensor_readings_by_device "
        "WHERE device_id=%s AND week_bucket=%s AND reading_ts=%s",
        (test_dev, test_week, now)
    )
    ok("Test row cleaned up")

    cluster.shutdown()

    print("\n  ══════════════════════════════════════════")
    print("  ✓  All checks passed. Ready to simulate.")
    print("\n  Next:")
    print("    python simulator/run_simulator.py --mode bulk --days 7")
    print("  ══════════════════════════════════════════\n")


if __name__ == "__main__":
    main()
