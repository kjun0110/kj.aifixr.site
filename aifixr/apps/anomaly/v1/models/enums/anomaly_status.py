from __future__ import annotations

from enum import Enum


class AnomalyStatus(str, Enum):
    NORMAL = "normal"
    ANOMALY = "anomaly"

