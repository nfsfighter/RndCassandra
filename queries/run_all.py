"""
queries/run_all.py
==================
Runs every query against the loaded dataset, times each one, prints a latency
table and writes docs/latency_results.md for the final report.

Anchoring: "last 24 hours" is measured back from the newest reading in the
table, not from the wall clock, so the numbers stay meaningful when you run this
days after the load.

Usage (from the project root):
    python -m queries.run_all
    python -m queries.run_all --device WH-YB-003 --site Yibal --runs 200
"""

import argparse
import pathlib
from datetime import datetime, timezone

from queries.common import benchmark, connect, utc
from queries.q1_device_last_24h import device_last_24h
from queries.q2_latest_reading import latest_reading
from queries.q3_site_alerts import site_alerts
from queries.q4_device_7d_summary import device_7d_summary
from queries.q5_anomaly_scan import anomaly_scan

RESULTS_FILE = pathlib.Path(__file__).parent.parent / "docs" / "latency_results.md"


def _shutdown():
    from ingestion.cassandra_client import shutdown
    shutdown()


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark the oilfield query library")
    ap.add_argument("--device", default="WH-LK-001")
    ap.add_argument("--site", default="Lekhwair")
    ap.add_argument("--runs", type=int, default=100)
    args = ap.parse_args()

    session = connect()
    newest = latest_reading(session, args.device, max_weeks_back=13)
    if newest is None:
        print(f"\n  No readings found for {args.device}. Load data first.\n")
        _shutdown()
        return
    as_of = utc(newest.reading_ts)
    s, dev, site = session, args.device, args.site

    # (label, callable, rows read/returned, runs)
    cases = [
        ("Q1  device last 24h",   lambda: device_last_24h(s, dev, as_of, 24),  len, args.runs),
        ("Q1b device last 1h",    lambda: device_last_24h(s, dev, as_of, 1),   len, args.runs),
        ("Q2  latest reading",    lambda: latest_reading(s, dev, as_of),       lambda r: 1 if r else 0, args.runs),
        ("Q3  site alerts 6h",    lambda: site_alerts(s, site, as_of, 6),      lambda r: r["rows_read"], args.runs),
        ("Q4  device 7d summary", lambda: device_7d_summary(s, dev, as_of, 7), lambda r: r["rows_read"], max(10, args.runs // 4)),
        ("Q5  anomalies 24h",     lambda: anomaly_scan(s, dev, as_of, 24),     len, args.runs),
        ("Q5b anomalies 7d",      lambda: anomaly_scan(s, dev, as_of, 168),    len, max(10, args.runs // 4)),
    ]

    print("\n  ══════════════════════════════════════════════════════════════════")
    print("    RndCassandra — Query latency benchmark")
    print("  ══════════════════════════════════════════════════════════════════")
    print(f"  Device {dev}   Site {site}   Anchored at {as_of:%Y-%m-%d %H:%M} UTC\n")
    print(f"  {'Query':<24}{'Rows':>9}{'p50 ms':>10}{'p99 ms':>10}{'max ms':>10}{'runs':>7}")
    print("  " + "─" * 68)

    results = []
    for label, fn, size_fn, runs in cases:
        rows = size_fn(fn())
        st = benchmark(fn, runs=runs)
        results.append((label, rows, st))
        print(f"  {label:<24}{rows:>9,}{st['p50_ms']:>10.1f}{st['p99_ms']:>10.1f}{st['max_ms']:>10.1f}{st['runs']:>7}")

    _write_report(results, dev, site, as_of)
    print(f"\n  Results written to {RESULTS_FILE}\n")
    _shutdown()


def _write_report(results, dev, site, as_of) -> None:
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Query latency results",
        "",
        f"- Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
        f"- Device: `{dev}`  Site: `{site}`  Anchored at: {as_of:%Y-%m-%d %H:%M} UTC",
        "- Setup: single-node Cassandra 4.1 in Docker, one Python client process",
        "- Latency is measured client-side (driver + network + Python decoding), warm cache",
        "",
        "| Query | Rows read | p50 (ms) | p99 (ms) | Max (ms) | Runs |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, rows, st in results:
        lines.append(
            f"| {label} | {rows:,} | {st['p50_ms']:.1f} | {st['p99_ms']:.1f} | {st['max_ms']:.1f} | {st['runs']} |"
        )
    RESULTS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
