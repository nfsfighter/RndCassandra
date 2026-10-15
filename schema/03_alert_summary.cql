-- =============================================================================
-- 03_alert_summary.cql
-- Table: alert_summary_by_site
--
-- QUERY THIS TABLE SERVES:
--   "How many anomalies at Lekhwair in the last 6 hours, by severity?"
--
-- WHY THIS TABLE EXISTS:
--   Cassandra has no GROUP BY engine. Querying all 8 Lekhwair devices
--   and aggregating in Python is too slow for a 30-second dashboard refresh.
--   This table is written at INGEST TIME by writer.py — one row per
--   site/hour/severity/device. Dashboard hits one partition, returns in <5ms.
--   This is the core Cassandra pattern: do aggregation work on the write path.
--
-- alert_hour format: YYYY-Www-HHH
--   e.g. "2026-W30-042" = ISO week 30, hour 42 of that week (Mon=0, Sun=167)
-- =============================================================================

USE oilfield_ks;

CREATE TABLE IF NOT EXISTS alert_summary_by_site (
    site_id          text,
    alert_hour       text,
    severity         text,
    device_id        text,
    alert_count      int,
    max_pressure_psi decimal,
    avg_temp_c       decimal,
    min_flow_bpd     decimal,
    PRIMARY KEY ((site_id, alert_hour), severity, device_id)
)
WITH CLUSTERING ORDER BY (severity DESC, device_id ASC)
AND comment = 'Hourly pre-aggregated anomaly summary per site. Written at ingest time.';
