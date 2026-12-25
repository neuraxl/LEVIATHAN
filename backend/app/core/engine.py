from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from threading import RLock
from uuid import uuid4

from pydantic import BaseModel, Field


class MissionStatus(str, Enum):
    DRAFT = "draft"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    RUNNING = "running"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


class MissionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    objective: str = Field(min_length=5, max_length=4000)
    created_by: str = Field(default="local-user", min_length=1, max_length=120)


class Mission(BaseModel):
    id: str
    title: str
    objective: str
    created_by: str
    status: MissionStatus
    created_at: datetime
    updated_at: datetime


class CoreEngine:
    """Small provider-neutral mission registry.

    This first milestone uses in-memory storage. It is intentionally replaceable
    by PostgreSQL in the persistence sprint.
    """

    def __init__(self) -> None:
        self._missions: dict[str, Mission] = {}
        self._lock = RLock()

    def health(self) -> dict[str, str | bool]:
        return {
            "service": "UNX2 CORE ENGINE",
            "status": "operational",
            "provider_required": False,
            "storage": "in-memory",
        }

    def create_mission(self, payload: MissionCreate) -> Mission:
        now = datetime.now(timezone.utc)
        mission = Mission(
            id=str(uuid4()),
            title=payload.title,
            objective=payload.objective,
            created_by=payload.created_by,
            status=MissionStatus.AWAITING_APPROVAL,
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._missions[mission.id] = mission
        return mission

    def list_missions(self) -> list[Mission]:
        with self._lock:
            return list(self._missions.values())

    def get_mission(self, mission_id: str) -> Mission | None:
        with self._lock:
            return self._missions.get(mission_id)

    def decide(self, mission_id: str, approve: bool) -> Mission | None:
        with self._lock:
            mission = self._missions.get(mission_id)
            if mission is None:
                return None
            if mission.status != MissionStatus.AWAITING_APPROVAL:
                raise ValueError("Only missions awaiting approval can be decided.")
            updated = mission.model_copy(update={
                "status": MissionStatus.APPROVED if approve else MissionStatus.REJECTED,
                "updated_at": datetime.now(timezone.utc),
            })
            self._missions[mission_id] = updated
            return updated


engine = CoreEngine()
