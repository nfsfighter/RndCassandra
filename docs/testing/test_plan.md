# Test plan

Project: Cassandra oilfield telemetry store (RndCassandra). This plan maps every success criterion in the objective to a test with a pass condition fixed before the test is run.

## Success criteria

- **1. Load a large dataset (millions of records)**: T1, T2, T3
- **2. Implement optimized Cassandra schemas**: T4, T5, T6, T7
- **3. Create analytical queries**: T8, T9, T10
- **4. Publish a basic dashboard or report**: T11, T12
- **Operational confidence (supporting evidence)**: T13, T14

## Test matrix

| ID | Criterion | Test | Type | Pass condition | Evidence file |
|---|---|---|---|---|---|
| T1 | C1 | Row reconciliation | Automated | 20 wells x 60,480 rows = 1,209,600 rows, same week buckets for every well; load log shows 0 errors | T1_pytest.log, T3 load logs |
| T2 | C1 | Data quality | Automated | No nulls; values in plausible ranges; flag and type agree with thresholds; site, operator and week bucket correct; newest-first order; anomaly rate 0.1%-5% | T2_pytest.log |
| T3 | C1 | Ingest throughput | Manual, 3 runs | 0 errors and at least 500 rows/sec (original plan target); record all three runs and the conditions | T3_load_run1.log to run3.log |
| T4 | C2 | Schema conformance | Automated | Partition key, clustering order, column types, TWCS (7 days), default TTL and counter table match the DDL files | T4_pytest.log |
| T5 | C2 | Partition size bound | Manual | Compacted partition maximum bytes below 104,857,600 (100 MB) | T5_tablestats.txt |
| T6 | C2 | Design experiment: no week_bucket | Manual | Result recorded either way; expected: the unbucketed partition grows without bound and reads slow down | T6_comparison.md |
| T7 | C2 | TTL active | Automated | `TTL()` on stored rows is greater than 0 and at most 7,776,000 s | T4_pytest.log |
| T8 | C3 | Query correctness | Automated | Q1-Q5 results reconcile with independent raw reads; Q3 counters equal raw anomaly counts exactly | T8_pytest.log |
| T9 | C3 | Query latency | Manual, 3 runs | p99 within the tiered targets below; all three runs reported | T9_run1.log to run3.log, docs/latency_results.md |
| T10 | C3 | Server-side trace | Manual | Trace shows one partition read per bucket and few SSTables touched | T10_trace_q1b.txt, T10_trace_q2.txt |
| T11 | C4 | Dashboard panel accuracy | Manual (M5) | Values agree for every panel | T11_panel_vs_cqlsh.png |
| T12 | C4 | Live refresh | Manual (M5) | Time-series panel advances with new readings within the refresh interval | T12_live.mp4 or screenshots |
| T13 | Ops | Persistence across restart | Manual | Row counts identical before and after | T13_before.log, T13_after.log |
| T14 | Ops | Reads under write load | Manual | p99 for Q2 and Q3 stays within 2x of the idle result | T14_run.log |

## Latency targets (T9, T14)

Set before the first benchmark run. Edit them now if you disagree, then do not change them after seeing results.

| Query | Rows read | Target p99 | Status |
|---|---:|---|---|
| Q2 latest reading | 1 | under 10 ms | Pass/fail |
| Q3 site alerts, 6 h | small | under 10 ms | Pass/fail |
| Q1b device last 1 h | about 360 | under 25 ms | Pass/fail |
| Q1 device last 24 h | about 8,640 | under 250 ms | Pass/fail |
| Q5 anomalies 24 h | about 8,640 scanned | under 250 ms | Pass/fail |
| Q4 device 7-day summary | about 60,000 | no target, record only | Expected to be slow |
| Q5b anomalies 7 d | about 60,000 scanned | no target, record only | Expected to be slow |

**Deviation from the original objective.** The original success criterion asked for every query under 100 ms. Measured latency in Cassandra follows the number of rows read or scanned, not the size of the table, so one flat limit is the wrong test: it would fail a 60,000-row read for reasons unrelated to schema quality. The targets above are tiered by rows read. Q4 and Q5b are deliberately recorded without a limit, because they are the evidence for adding rollup tables.

## Method rules

1. **Clean dataset.** Tests assume one bulk load into truncated tables. Counters are not idempotent, so a repeated or interrupted load breaks T8 (Q3). If in doubt, truncate both tables and reload.
2. **Anchoring.** Time windows are measured back from the newest reading, not the wall clock, so results stay valid on later days.
3. **Three runs.** Report all three for T3, T9 and T14, not the best one.
4. **Warm cache.** Benchmarks repeat identical queries, so latency is warm-cache and client-side (driver, network and Python decoding included). State this wherever results are quoted.
5. **Failures are findings.** A miss is recorded with its cause, not hidden or re-run until it passes.
6. **Independent ground truth.** Query tests compare with raw reads made by separate statements, so a fast but wrong query cannot pass.

## Environment record

Fill in once per test session in `test_results.md`: Cassandra image tag, Python version, OS, host CPU and RAM, Docker memory limit, Cassandra heap setting, row count, Git commit.

## How to run

```powershell
# one-time: activate the environment, then from the project root
python -m pytest | Tee-Object docs/testing/evidence/T_all_automated.log
python -m pytest tests/test_query_correctness.py | Tee-Object docs/testing/evidence/T8_pytest.log
python -m queries.run_all | Tee-Object docs/testing/evidence/T9_run1.log
```

Tests are skipped, not failed, when Cassandra is unreachable. A skipped test is not a pass. Check the summary line for `skipped`.
