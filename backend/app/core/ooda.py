from __future__ import annotations

import json
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.meta_arbiter import ArbitrationRequest, MetaArbiter
from app.core.persistence import SQLiteStore, default_store
from app.core.red_team import RedTeam, RedTeamRequest
from app.core.vault import ArtifactVault


class OODACycleRequest(BaseModel):
    objective: str = Field(min_length=5, max_length=2000)
    proposals: list = Field(min_length=2, max_length=8)
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    claims: list[str] = Field(default_factory=list, max_length=20)
    evidence: list[str] = Field(default_factory=list, max_length=30)
    declared_risks: list[str] = Field(default_factory=list, max_length=20)
    created_by: str = Field(default="local-user", min_length=1, max_length=120)


class OODAPipeline:
    """Deterministic OODA orchestration with durable cycle and decision records."""

    def __init__(self, vault: ArtifactVault | None = None, store: SQLiteStore | None = None):
        self.vault = vault or ArtifactVault()
        self.store = store or default_store
        self.arbiter = MetaArbiter()
        self.red_team = RedTeam()
        self._lock = RLock()

    def create_cycle(self, request: OODACycleRequest) -> dict:
        arbitration = self.arbiter.arbitrate(ArbitrationRequest(
            objective=request.objective, proposals=request.proposals
        ))
        recommended = arbitration["ranking"][0]
        review = self.red_team.review(RedTeamRequest(
            target_title=recommended["title"], objective=request.objective,
            proposal=recommended["summary"], assumptions=request.assumptions,
            claims=request.claims, evidence=request.evidence,
            declared_risks=request.declared_risks,
        ))
        cycle_id = str(uuid4())
        status = (
            "blocked_pending_evidence" if review["posture"] == "blocked_pending_evidence"
            else "requires_major_revision" if review["posture"] == "requires_major_revision"
            else "awaiting_human_decision"
        )
        report = {
            "cycle_id": cycle_id,
            "observe": {"objective": request.objective, "proposal_count": len(request.proposals)},
            "orient": {"method": arbitration["method"], "ranking": arbitration["ranking"]},
            "challenge": review,
            "decide": {"recommended_proposal_id": arbitration["recommended_proposal_id"], "status": status},
            "act": {"status": "not_started", "requires_human_approval": True},
        }
        artifact = self.vault.store(
            f"ooda-{cycle_id}.json", json.dumps(report, ensure_ascii=False, indent=2),
            request.created_by,
        )
        cycle = {
            "id": cycle_id, "objective": request.objective,
            "phase": "act" if status == "awaiting_human_decision" else "decide",
            "status": status, "arbitration": arbitration, "red_team": review,
            "recommended_proposal_id": arbitration["recommended_proposal_id"],
            "artifact": artifact, "created_by": request.created_by,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "decision": None, "decided_at": None, "execution": "not_started",
        }
        with self._lock:
            self.store.put("ooda_cycles", cycle_id, cycle)
        return cycle

    def get_cycle(self, cycle_id: str) -> dict | None:
        return self.store.get("ooda_cycles", cycle_id)

    def list_cycles(self) -> list[dict]:
        return self.store.list("ooda_cycles")

    def decide(self, cycle_id: str, approve: bool, decided_by: str) -> dict | None:
        with self._lock:
            cycle = self.get_cycle(cycle_id)
            if cycle is None:
                return None
            if cycle["status"] not in (
                "awaiting_human_decision", "blocked_pending_evidence", "requires_major_revision"
            ):
                raise ValueError("This OODA cycle has already been decided.")
            if approve and cycle["status"] != "awaiting_human_decision":
                raise ValueError("Approval blocked: resolve critical evidence gaps and major findings first.")
            cycle["decision"] = {
                "outcome": "approved" if approve else "rejected",
                "decided_by": decided_by,
                "note": "Decision recorded; no mission execution is triggered.",
            }
            cycle["status"] = "approved" if approve else "rejected"
            cycle["phase"] = "act"
            cycle["decided_at"] = datetime.now(timezone.utc).isoformat()
            cycle["decision_artifact"] = self.vault.store(
                f"ooda-decision-{cycle_id}.json",
                json.dumps(cycle, ensure_ascii=False, indent=2), decided_by,
            )
            self.store.put("ooda_cycles", cycle_id, cycle)
            return cycle


ooda_pipeline = OODAPipeline()
