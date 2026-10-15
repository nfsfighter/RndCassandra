"""
simulator/devices.py
====================
Device registry — 20 wellhead sensors across 3 PDO field sites.
Single source of truth for baselines and anomaly thresholds.

Sites: Lekhwair (8 wells), Yibal (7 wells), Marmul (5 wells)
Naming: WH-{SITE}-{NUM}  e.g. WH-LK-001
"""

from dataclasses import dataclass
from typing import List


@dataclass
class Device:
    device_id:            str
    site_id:              str
    operator:             str
    baseline_pressure:    float   # PSI
    baseline_temp:        float   # deg C
    baseline_flow:        float   # barrels per day
    pressure_high:        float
    pressure_low:         float
    temp_high:            float
    flow_low:             float
    anomaly_probability:  float = 0.02


DEVICES: List[Device] = [
    # Lekhwair — 8 wells
    Device("WH-LK-001","Lekhwair","PDO",2800,92,1400,3400,1800,115,600,0.02),
    Device("WH-LK-002","Lekhwair","PDO",3100,98,1650,3600,2000,118,700,0.03),
    Device("WH-LK-003","Lekhwair","PDO",2600,88,1200,3200,1600,112,500,0.02),
    Device("WH-LK-004","Lekhwair","PDO",2400,85,980, 3000,1500,110,400,0.04),
    Device("WH-LK-005","Lekhwair","PDO",3000,95,1550,3500,1900,116,650,0.02),
    Device("WH-LK-006","Lekhwair","PDO",2700,90,1300,3300,1700,114,550,0.02),
    Device("WH-LK-007","Lekhwair","PDO",2900,93,1480,3450,1850,115,620,0.03),
    Device("WH-LK-008","Lekhwair","PDO",2500,87,1100,3100,1600,111,450,0.02),
    # Yibal — 7 wells
    Device("WH-YB-001","Yibal","PDO",1800,75,650,2400,1100,100,280,0.03),
    Device("WH-YB-002","Yibal","PDO",2000,78,720,2600,1200,102,300,0.02),
    Device("WH-YB-003","Yibal","PDO",1600,72,580,2200,1000,98, 250,0.05),
    Device("WH-YB-004","Yibal","PDO",2100,80,780,2700,1300,104,320,0.02),
    Device("WH-YB-005","Yibal","PDO",1900,76,680,2500,1150,101,290,0.03),
    Device("WH-YB-006","Yibal","PDO",2200,82,850,2800,1400,106,360,0.02),
    Device("WH-YB-007","Yibal","PDO",1700,74,610,2300,1050,99, 260,0.04),
    # Marmul — 5 wells
    Device("WH-MM-001","Marmul","PDO",1200,68,420,1800,700,92,180,0.03),
    Device("WH-MM-002","Marmul","PDO",1400,71,510,2000,850,95,210,0.02),
    Device("WH-MM-003","Marmul","PDO",1100,66,380,1700,650,90,160,0.06),
    Device("WH-MM-004","Marmul","PDO",1300,70,460,1900,780,93,200,0.03),
    Device("WH-MM-005","Marmul","PDO",1500,73,550,2100,900,96,230,0.02),
]

DEVICE_MAP = {d.device_id: d for d in DEVICES}
