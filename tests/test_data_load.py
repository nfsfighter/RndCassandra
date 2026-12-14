"""
T1 - Row reconciliation (success criterion 1: load millions of records)

Pass condition: every registered well has exactly EXPECTED_DAYS x 8,640 rows,
spread over the same week buckets, giving 1,209,600 rows in total for 7 days.
"""

from simulator.devices import DEVICES


def test_t1_every_registered_well_has_data(partitions):
    expected = {d.device_id for d in DEVICES}
    found = set(partitions)
    assert found == expected, f"missing={sorted(expected - found)} unexpected={sorted(found - expected)}"


def test_t1_every_well_has_expected_row_count(device_counts, cfg):
    wrong = {dev: n for dev, n in device_counts.items() if n != cfg.rows_per_device}
    assert not wrong, f"expected {cfg.rows_per_device:,} rows per well, got {wrong}"


def test_t1_total_row_count(device_counts, cfg):
    total = sum(device_counts.values())
    assert total == len(DEVICES) * cfg.rows_per_device, f"total rows = {total:,}"


def test_t1_all_wells_share_the_same_week_buckets(partitions):
    layouts = {tuple(buckets) for buckets in partitions.values()}
    assert len(layouts) == 1, f"wells differ in week buckets: {layouts}"
