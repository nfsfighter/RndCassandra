"""
tests/checks.py
===============
Pure data-quality logic, kept free of any database access so it can be unit
tested offline and reused by test_data_quality.py.
"""

from collections import defaultdict

from queries.common import utc, week_bucket

REQUIRED_FIELDS = ("pressure_psi", "temp_c", "flow_rate_bpd", "anomaly_flag", "site_id", "operator")


def classify(dev, pressure, temp, flow):
    """Same rule, same order, as simulator/generator.py."""
    if pressure > dev.pressure_high:
        return "pressure_high"
    if pressure < dev.pressure_low:
        return "pressure_low"
    if temp > dev.temp_high:
        return "temp_high"
    if flow < dev.flow_low:
        return "flow_low"
    return None


def quality_violations(rows, device_map):
    """Check every row. Returns {check_name: [example, ...]} (empty dict = clean)."""
    bad = defaultdict(list)

    def flag(name, r):
        bad[name].append(f"{r.device_id} {r.week_bucket} {r.reading_ts}")

    for r in rows:
        dev = device_map.get(r.device_id)
        if dev is None:
            flag("unknown_device", r)
            continue
        if any(getattr(r, f) is None for f in REQUIRED_FIELDS):
            flag("null_field", r)
            continue

        p, t, f = float(r.pressure_psi), float(r.temp_c), float(r.flow_rate_bpd)

        if not 0 < p < dev.pressure_high * 1.2:
            flag("pressure_out_of_range", r)
        if not 0 < t < dev.temp_high * 1.2:
            flag("temp_out_of_range", r)
        if not 0 <= f < dev.baseline_flow * 1.5:
            flag("flow_out_of_range", r)
        if bool(r.anomaly_flag) != (r.anomaly_type is not None):
            flag("flag_type_mismatch", r)
        if classify(dev, p, t, f) != r.anomaly_type:
            flag("classification_mismatch", r)
        if r.site_id != dev.site_id:
            flag("site_mismatch", r)
        if r.operator != dev.operator:
            flag("operator_mismatch", r)
        if week_bucket(utc(r.reading_ts)) != r.week_bucket:
            flag("bucket_mismatch", r)

    return dict(bad)


def describe(violations, limit=3):
    return "; ".join(f"{name}: {len(ex)} rows, e.g. {ex[:limit]}" for name, ex in violations.items())
