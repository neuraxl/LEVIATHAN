from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from threading import RLock
from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.persistence import SQLiteStore, default_store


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
    """Provider-neutral mission registry backed by durable SQLite records."""

    def __init__(self, store: SQLiteStore | None = None) -> None:
        self.store = store or default_store
        self._lock = RLock()

    def health(self) -> dict[str, str | bool]:
        return {
            "service": "UNX2 CORE ENGINE",
            "status": "operational",
            "provider_required": False,
            "storage": "sqlite",
        }

    def create_mission(self, payload: MissionCreate) -> Mission:
        now = datetime.now(timezone.utc)
        mission = Mission(
            id=str(uuid4()), title=payload.title, objective=payload.objective,
            created_by=payload.created_by, status=MissionStatus.AWAITING_APPROVAL,
            created_at=now, updated_at=now,
        )
        with self._lock:
            self.store.put("missions", mission.id, mission.model_dump(mode="json"))
        return mission

    def list_missions(self) -> list[Mission]:
        return [Mission.model_validate(item) for item in self.store.list("missions")]

    def get_mission(self, mission_id: str) -> Mission | None:
        payload = self.store.get("missions", mission_id)
        return Mission.model_validate(payload) if payload else None

    def decide(self, mission_id: str, approve: bool) -> Mission | None:
        with self._lock:
            mission = self.get_mission(mission_id)
            if mission is None:
                return None
            if mission.status != MissionStatus.AWAITING_APPROVAL:
                raise ValueError("Only missions awaiting approval can be decided.")
            updated = mission.model_copy(update={
                "status": MissionStatus.APPROVED if approve else MissionStatus.REJECTED,
                "updated_at": datetime.now(timezone.utc),
            })
            self.store.put("missions", mission_id, updated.model_dump(mode="json"))
            return updated


engine = CoreEngine()
