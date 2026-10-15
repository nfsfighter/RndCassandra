"""
setup/init_keyspace.py
======================
One-time provisioning script. Creates the keyspace and all tables.
Safe to re-run — all CQL uses IF NOT EXISTS.

Why this exists
---------------
Cassandra does not auto-create schemas on first connection.
This script connects, waits for the cluster to be ready,
applies every .cql file in /schema in order, then validates
the expected tables exist before exiting.

Usage
-----
  python setup/init_keyspace.py
"""

import os
import sys
import time
import pathlib
from cassandra.cluster import Cluster, NoHostAvailable
from cassandra.policies import ExponentialReconnectionPolicy
from dotenv import load_dotenv

load_dotenv()

HOSTS      = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
PORT       = int(os.getenv("CASSANDRA_PORT", "9042"))
KEYSPACE   = os.getenv("CASS_KEYSPACE", "oilfield_ks")
SCHEMA_DIR = pathlib.Path(__file__).parent.parent / "schema"

EXPECTED_TABLES = [
    "sensor_readings_by_device",
    "alert_summary_by_site",
]


def wait_for_cassandra(retries=15, delay=10):
    print(f"\n  Connecting to Cassandra at {HOSTS[0]}:{PORT} ...")
    for attempt in range(1, retries + 1):
        try:
            cluster = Cluster(HOSTS, port=PORT,
                reconnection_policy=ExponentialReconnectionPolicy(1, 10))
            session = cluster.connect()
            row = session.execute("SELECT release_version FROM system.local").one()
            cluster.shutdown()
            print(f"  ✓  Cassandra {row[0]} is ready")
            return
        except NoHostAvailable:
            print(f"  ·  Attempt {attempt}/{retries} — retrying in {delay}s ...")
            time.sleep(delay)
    print("  ✗  Cassandra did not become ready. Run: docker compose logs cassandra")
    sys.exit(1)


def apply_cql_file(session, filepath):
    print(f"\n  Applying {filepath.name} ...")
    raw = filepath.read_text()
    statements = []
    current = []
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or stripped == "":
            continue
        current.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current).strip().rstrip(";")
            if stmt:
                statements.append(stmt)
            current = []
    for stmt in statements:
        try:
            session.execute(stmt)
            print(f"    ✓  {stmt.replace(chr(10), ' ')[:72]}")
        except Exception as exc:
            print(f"    ✗  FAILED: {exc}")
            sys.exit(1)


def validate_tables(session):
    print("\n  Validating tables ...")
    rows   = list(session.execute("DESCRIBE TABLES"))
    tables = [r[0] for r in rows]
    missing = [t for t in EXPECTED_TABLES if t not in tables]
    if missing:
        print(f"  ✗  Missing: {missing}")
        sys.exit(1)
    for t in EXPECTED_TABLES:
        print(f"    ✓  {t}")


def main():
    print("\n  ══════════════════════════════════════════")
    print("    RndCassandra — Schema Init")
    print("  ══════════════════════════════════════════")

    wait_for_cassandra()

    cluster = Cluster(HOSTS, port=PORT,
        reconnection_policy=ExponentialReconnectionPolicy(1, 10))
    session = cluster.connect()

    for cql_file in sorted(SCHEMA_DIR.glob("*.cql")):
        apply_cql_file(session, cql_file)

    session.execute(f"USE {KEYSPACE}")
    validate_tables(session)
    cluster.shutdown()

    print("\n  ══════════════════════════════════════════")
    print("  ✓  Keyspace and tables ready.")
    print(f"     Keyspace : {KEYSPACE}")
    print(f"     Tables   : {', '.join(EXPECTED_TABLES)}")
    print("\n  Next:")
    print("    python setup/verify_cluster.py")
    print("  ══════════════════════════════════════════\n")


if __name__ == "__main__":
    main()
