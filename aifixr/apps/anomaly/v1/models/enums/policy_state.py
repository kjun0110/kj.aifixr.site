from __future__ import annotations

from enum import Enum


class PolicyState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

