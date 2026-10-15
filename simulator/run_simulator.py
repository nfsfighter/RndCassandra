"""
simulator/run_simulator.py
==========================
Entry point for data generation.

Modes
-----
  bulk      — loads N days of historical data as fast as possible
              20 devices x 6 reads/min x 60min x 24h x 7 days = 1,209,600 rows
  realtime  — emits one batch per interval (live Grafana demo mode)

Usage
-----
  python simulator/run_simulator.py --mode bulk --days 7
  python simulator/run_simulator.py --mode realtime --interval 10
"""

import argparse
import time
from datetime import datetime, timedelta, timezone

from simulator.devices import DEVICES
from simulator.generator import generate_reading
from ingestion.writer import Writer


def parse_args():
    p = argparse.ArgumentParser(description="Oilfield Telemetry Simulator")
    p.add_argument("--mode",        choices=["bulk","realtime"], default="bulk")
    p.add_argument("--days",        type=int, default=7,  help="Days to generate (bulk)")
    p.add_argument("--interval",    type=int, default=10, help="Seconds between batches (realtime)")
    p.add_argument("--concurrency", type=int, default=50, help="Concurrent Cassandra writes")
    return p.parse_args()


def print_progress(done, total, start, mode):
    elapsed = time.time() - start
    rate    = done / elapsed if elapsed > 0 else 0
    pct     = done / total * 100 if total > 0 else 0
    eta     = f"  ETA {(total-done)/rate:.0f}s" if rate > 0 and mode == "bulk" else ""
    print(f"  ▶  {done:>10,} rows  |  {rate:>7.0f} rows/sec  |  {pct:>5.1f}%{eta}")


def run_bulk(writer, days, concurrency):
    interval_sec = 10
    now          = datetime.now(timezone.utc)
    start_ts     = now - timedelta(days=days)
    steps        = (days * 24 * 3600) // interval_sec
    total_rows   = steps * len(DEVICES)

    print(f"\n  Mode    : bulk")
    print(f"  Devices : {len(DEVICES)}")
    print(f"  Days    : {days}")
    print(f"  Total   : {total_rows:,} rows\n")

    rows_done  = 0
    start_time = time.time()
    batch      = []
    BATCH_SIZE = 500

    for step in range(steps):
        ts = start_ts + timedelta(seconds=step * interval_sec)
        for device in DEVICES:
            batch.append(generate_reading(device, ts))
            if len(batch) >= BATCH_SIZE:
                writer.write_batch(batch, concurrency=concurrency)
                rows_done += len(batch)
                batch = []
                if rows_done % 10_000 < BATCH_SIZE:
                    print_progress(rows_done, total_rows, start_time, "bulk")

    if batch:
        writer.write_batch(batch, concurrency=concurrency)
        rows_done += len(batch)

    elapsed = time.time() - start_time
    print(f"\n  ✓  Done — {rows_done:,} rows in {elapsed:.1f}s "
          f"({rows_done/elapsed:.0f} rows/sec)")
    print(f"\n  Verify:")
    print(f"    SELECT COUNT(*) FROM oilfield_ks.sensor_readings_by_device;")


def run_realtime(writer, interval_sec, concurrency):
    print(f"\n  Mode    : realtime")
    print(f"  Devices : {len(DEVICES)}")
    print(f"  Every   : {interval_sec}s  ({len(DEVICES)*(60//interval_sec)} rows/min)")
    print("\n  Ctrl+C to stop.\n")

    total = 0
    batch_num = 0
    try:
        while True:
            t0  = time.time()
            now = datetime.now(timezone.utc)
            batch = [generate_reading(d, now) for d in DEVICES]
            writer.write_batch(batch, concurrency=concurrency)
            total     += len(batch)
            batch_num += 1
            ms = (time.time() - t0) * 1000
            print(f"  [{now.strftime('%H:%M:%S')}]  batch {batch_num:>4}  "
                  f"|  {len(batch)} rows  |  {ms:.1f}ms  |  {total:,} total")
            time.sleep(max(0, interval_sec - (time.time() - t0)))
    except KeyboardInterrupt:
        print(f"\n  Stopped. Total rows: {total:,}")


def main():
    args   = parse_args()
    writer = Writer()
    print("\n  ══════════════════════════════════════════")
    print("    RndCassandra — Simulator")
    print("  ══════════════════════════════════════════")
    if args.mode == "bulk":
        run_bulk(writer, args.days, args.concurrency)
    else:
        run_realtime(writer, args.interval, args.concurrency)
    writer.close()


if __name__ == "__main__":
    main()
