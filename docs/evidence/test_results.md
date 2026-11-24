# Test results

Fill in as tests are run. Each entry links to a file in `evidence/`. Plan and pass conditions: `test_plan.md`.

## Environment

| Item | Value |
|---|---|
| Date | |
| Git commit | |
| Cassandra image | cassandra:4.1 |
| Python | |
| Host OS / CPU / RAM | |
| Docker memory limit | |
| Heap (MAX_HEAP_SIZE) | 2G |
| Dataset | 20 simulated wells, 7 days, 1,209,600 rows (state any deviation) |

## Summary

| ID | Test | Result |
|---|---|---|
| T1 | Row reconciliation | Not run |
| T2 | Data quality | Not run |
| T3 | Ingest throughput | Not run |
| T4 | Schema conformance | Not run |
| T5 | Partition size bound | Not run |
| T6 | Design experiment: no week_bucket | Not run |
| T7 | TTL active | Not run |
| T8 | Query correctness | Not run |
| T9 | Query latency | Not run |
| T10 | Server-side trace | Not run |
| T11 | Dashboard panel accuracy | Not run |
| T12 | Live refresh | Not run |
| T13 | Persistence across restart | Not run |
| T14 | Reads under write load | Not run |

## Detail

### T1: Row reconciliation

- **Criterion:** 1. Load a large dataset (millions of records)
- **Type:** Automated
- **Procedure:** `python -m pytest tests/test_data_load.py`
- **Pass condition:** 20 wells x 60,480 rows = 1,209,600 rows, same week buckets for every well; load log shows 0 errors
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T1_pytest.log, T3 load logs`
- **Notes / findings:**

### T2: Data quality

- **Criterion:** 1. Load a large dataset (millions of records)
- **Type:** Automated
- **Procedure:** `python -m pytest tests/test_data_quality.py`
- **Pass condition:** No nulls; values in plausible ranges; flag and type agree with thresholds; site, operator and week bucket correct; newest-first order; anomaly rate 0.1%-5%
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T2_pytest.log`
- **Notes / findings:**

### T3: Ingest throughput

- **Criterion:** 1. Load a large dataset (millions of records)
- **Type:** Manual, 3 runs
- **Procedure:** Truncate both tables, run `python -m simulator.run_simulator --mode bulk --days 7`, repeat 3 times
- **Pass condition:** 0 errors and at least 500 rows/sec (original plan target); record all three runs and the conditions
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T3_load_run1.log to run3.log`
- **Notes / findings:**

### T4: Schema conformance

- **Criterion:** 2. Implement optimized Cassandra schemas
- **Type:** Automated
- **Procedure:** `python -m pytest tests/test_schema.py`
- **Pass condition:** Partition key, clustering order, column types, TWCS (7 days), default TTL and counter table match the DDL files
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T4_pytest.log`
- **Notes / findings:**

### T5: Partition size bound

- **Criterion:** 2. Implement optimized Cassandra schemas
- **Type:** Manual
- **Procedure:** `nodetool tablestats oilfield_ks.sensor_readings_by_device`
- **Pass condition:** Compacted partition maximum bytes below 104,857,600 (100 MB)
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T5_tablestats.txt`
- **Notes / findings:**

### T6: Design experiment: no week_bucket

- **Criterion:** 2. Implement optimized Cassandra schemas
- **Type:** Manual
- **Procedure:** Load the same data into a table keyed by device_id only; compare partition size and read latency with the real table
- **Pass condition:** Result recorded either way; expected: the unbucketed partition grows without bound and reads slow down
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T6_comparison.md`
- **Notes / findings:**

### T7: TTL active

- **Criterion:** 2. Implement optimized Cassandra schemas
- **Type:** Automated
- **Procedure:** `python -m pytest tests/test_schema.py -k t7`
- **Pass condition:** `TTL()` on stored rows is greater than 0 and at most 7,776,000 s
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T4_pytest.log`
- **Notes / findings:**

### T8: Query correctness

- **Criterion:** 3. Create analytical queries
- **Type:** Automated
- **Procedure:** `python -m pytest tests/test_query_correctness.py`
- **Pass condition:** Q1-Q5 results reconcile with independent raw reads; Q3 counters equal raw anomaly counts exactly
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T8_pytest.log`
- **Notes / findings:**

### T9: Query latency

- **Criterion:** 3. Create analytical queries
- **Type:** Manual, 3 runs
- **Procedure:** `python -m queries.run_all` three times
- **Pass condition:** p99 within the tiered targets below; all three runs reported
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T9_run1.log to run3.log, docs/latency_results.md`
- **Notes / findings:**

### T10: Server-side trace

- **Criterion:** 3. Create analytical queries
- **Type:** Manual
- **Procedure:** In cqlsh: `TRACING ON;` then run the Q1b and Q2 statements
- **Pass condition:** Trace shows one partition read per bucket and few SSTables touched
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T10_trace_q1b.txt, T10_trace_q2.txt`
- **Notes / findings:**

### T11: Dashboard panel accuracy

- **Criterion:** 4. Publish a basic dashboard or report
- **Type:** Manual (M5)
- **Procedure:** Compare each Grafana panel value with the same query in cqlsh
- **Pass condition:** Values agree for every panel
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T11_panel_vs_cqlsh.png`
- **Notes / findings:**

### T12: Live refresh

- **Criterion:** 4. Publish a basic dashboard or report
- **Type:** Manual (M5)
- **Procedure:** Run `--mode realtime` and watch the dashboard
- **Pass condition:** Time-series panel advances with new readings within the refresh interval
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T12_live.mp4 or screenshots`
- **Notes / findings:**

### T13: Persistence across restart

- **Criterion:** Operational confidence (supporting evidence)
- **Type:** Manual
- **Procedure:** Run T1, `docker restart oilfield_cassandra`, wait for ready, run T1 again
- **Pass condition:** Row counts identical before and after
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T13_before.log, T13_after.log`
- **Notes / findings:**

### T14: Reads under write load

- **Criterion:** Operational confidence (supporting evidence)
- **Type:** Manual
- **Procedure:** Run `--mode realtime` in one terminal and `python -m queries.run_all` in another
- **Pass condition:** p99 for Q2 and Q3 stays within 2x of the idle result
- **Date / commit:**
- **Actual result:**
- **Result:** NOT RUN
- **Evidence:** `evidence/T14_run.log`
- **Notes / findings:**
