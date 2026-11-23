"""
simulator/generator.py

Generates one realistic sensor reading per device per timestamp.
Stateless each call is independent. No Cassandra dependency.
Added Anomaly to have real world data for testing the alerting and dashboard.

Signal model
  Base value  = device baseline x diurnal factor
  Noise       = Gaussian ±2% (natural sensor variation)
  Spike       = random event at device.anomaly_probability
  Diurnal     = ±5% cycle peaking at 14:00 (Omani afternoon heat)
"""

import random
import math
from datetime import datetime
from typing import Dict, Any

from simulator.devices import Device

ANOMALY_SCALE = 0.25   # fraction of device.anomaly_probability; ~0.75% of readings (test data with anomolies)

def _diurnal(ts: datetime) -> float:
    """±5% multiplier based on hour of day. Peak at 14:00."""
    hour  = ts.hour + ts.minute / 60.0
    phase = (hour - 14.0) * (2 * math.pi / 24.0)
    return 1.0 + 0.05 * math.cos(phase)


def _spike(value: float, pct: float = 0.18) -> float:
    """Apply a sudden high or low spike."""
    direction = 1 if random.random() > 0.5 else -1
    return value * (1 + direction * pct * random.uniform(0.5, 1.0)) 


def generate_reading(device: Device, ts: datetime) -> Dict[str, Any]:
    """
    Return a dict matching sensor_readings_by_device columns exactly.
    week_bucket uses ISO 8601 format: YYYY-Www  e.g. '2026-W30'
    """
    d = _diurnal(ts)

    pressure = device.baseline_pressure * d * random.gauss(1.0, 0.02)
    temp     = device.baseline_temp     * d * random.gauss(1.0, 0.015)
    flow     = device.baseline_flow         * random.gauss(1.0, 0.025)

    
    if random.random() < device.anomaly_probability * ANOMALY_SCALE:
        kind = random.choice(["pressure_high", "pressure_low", "temp_high", "flow_low"])
        over = random.uniform(1.02, 1.12)          # 2-12% beyond the threshold
        if   kind == "pressure_high": pressure = device.pressure_high * over
        elif kind == "pressure_low":  pressure = device.pressure_low  / over
        elif kind == "temp_high":     temp     = device.temp_high     * over
        else:                         flow     = device.flow_low      / over

    pressure = round(pressure, 2)
    temp     = round(temp, 2)
    flow     = round(max(flow, 0), 2)

    anomaly_type = None
    if   pressure > device.pressure_high: anomaly_type = "pressure_high"
    elif pressure < device.pressure_low:  anomaly_type = "pressure_low"
    elif temp     > device.temp_high:     anomaly_type = "temp_high"
    elif flow     < device.flow_low:      anomaly_type = "flow_low"

    return {
        "device_id":     device.device_id,
        "week_bucket":   ts.strftime("%G-W%V"),
        "reading_ts":    ts,
        "pressure_psi":  pressure,
        "temp_c":        temp,
        "flow_rate_bpd": flow,
        "anomaly_flag":  anomaly_type is not None,
        "anomaly_type":  anomaly_type,
        "site_id":       device.site_id,
        "operator":      device.operator,
    }
