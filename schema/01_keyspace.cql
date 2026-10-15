-- =============================================================================
-- 01_keyspace.cql
-- Creates the oilfield_ks keyspace.
-- Run first. Safe to re-run (IF NOT EXISTS).
-- Usage: cqlsh -f schema/01_keyspace.cql
--        OR: python setup/init_keyspace.py  (recommended)
-- =============================================================================

CREATE KEYSPACE IF NOT EXISTS oilfield_ks
WITH replication = {
    'class'       : 'NetworkTopologyStrategy',
    'datacenter1' : 1
}
AND durable_writes = true;

DESCRIBE KEYSPACE oilfield_ks;
