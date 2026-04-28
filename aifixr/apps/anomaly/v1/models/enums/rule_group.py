from __future__ import annotations

from enum import Enum


class RuleGroup(str, Enum):
    PHYSICAL = "physical"
    TIMESERIES = "timeseries"
    RELATION = "relation"

