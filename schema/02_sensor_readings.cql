-- =============================================================================
-- 02_sensor_readings.cql
-- Table: sensor_readings_by_device
--
-- QUERY THIS TABLE SERVES:
--   "Give me all readings for device WH-LK-001 in the last 24 hours"
--
-- PARTITION KEY: (device_id, week_bucket)
--   device_id   — co-locates all readings for one well on one node
--   week_bucket — prevents wide partitions (caps at ~60,480 rows/week/device)
--
-- CLUSTERING: reading_ts DESC
--   Most recent readings first — "last 24h" query reads from top and stops
--
-- COMPACTION: TimeWindowCompactionStrategy (TWCS), 7-day windows
--   Designed for time-series. Drops expired SSTables cleanly with no
--   tombstone accumulation. Never use STCS for time-series workloads.
--
-- TTL: 90 days (7,776,000 seconds)
--   Operational hot window. Expired data auto-removed by TWCS.
-- =============================================================================

USE oilfield_ks;

CREATE TABLE IF NOT EXISTS sensor_readings_by_device (
    device_id       text,
    week_bucket     text,
    reading_ts      timestamp,
    pressure_psi    decimal,
    temp_c          decimal,
    flow_rate_bpd   decimal,
    anomaly_flag    boolean,
    anomaly_type    text,
    site_id         text,
    operator        text,
    PRIMARY KEY ((device_id, week_bucket), reading_ts)
)
WITH CLUSTERING ORDER BY (reading_ts DESC)
AND compaction = {
    'class'                  : 'org.apache.cassandra.db.compaction.TimeWindowCompactionStrategy',
    'compaction_window_unit' : 'DAYS',
    'compaction_window_size' : 7
}
AND default_time_to_live = 7776000
AND comment = 'Wellhead sensor readings bucketed by ISO week. One partition per device per week.';
