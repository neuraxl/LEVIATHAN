from __future__ import annotations

import json
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.meta_arbiter import ArbitrationRequest, MetaArbiter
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


class OODACycle:
    def __init__(self, cycle_id: str, objective: str, arbitration: dict,
                 red_team_review: dict, artifact: dict, created_by: str):
        self.id = cycle_id
        self.objective = objective
        self.phase = "decide"
        self.status = "awaiting_human_decision"
        self.arbitration = arbitration
        self.red_team = red_team_review
        self.recommended_proposal_id = arbitration["recommended_proposal_id"]
        self.artifact = artifact
        self.created_by = created_by
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.decision = None
        self.decided_at = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "objective": self.objective, "phase": self.phase,
            "status": self.status, "arbitration": self.arbitration,
            "red_team": self.red_team,
            "recommended_proposal_id": self.recommended_proposal_id,
            "artifact": self.artifact, "created_by": self.created_by,
            "created_at": self.created_at, "decision": self.decision,
            "decided_at": self.decided_at,
            "execution": "not_started",
        }


class OODAPipeline:
    """Deterministic OODA orchestration. ACT records a human decision only."""

    def __init__(self, vault: ArtifactVault | None = None):
        self.vault = vault or ArtifactVault()
        self.arbiter = MetaArbiter()
        self.red_team = RedTeam()
        self._cycles: dict[str, OODACycle] = {}
        self._lock = RLock()

    def create_cycle(self, request: OODACycleRequest) -> dict:
        arbitration_request = ArbitrationRequest(
            objective=request.objective, proposals=request.proposals
        )
        arbitration = self.arbiter.arbitrate(arbitration_request)
        recommended = arbitration["ranking"][0]
        review_request = RedTeamRequest(
            target_title=recommended["title"],
            objective=request.objective,
            proposal=recommended["summary"],
            assumptions=request.assumptions,
            claims=request.claims,
            evidence=request.evidence,
            declared_risks=request.declared_risks,
        )
        review = self.red_team.review(review_request)
        cycle_id = str(uuid4())
        phase_status = "blocked_pending_evidence" if review["posture"] == "blocked_pending_evidence" else (
            "requires_major_revision" if review["posture"] == "requires_major_revision"
            else "awaiting_human_decision"
        )
        report = {
            "cycle_id": cycle_id,
            "observe": {"objective": request.objective, "proposal_count": len(request.proposals)},
            "orient": {"method": arbitration["method"], "ranking": arbitration["ranking"]},
            "challenge": review,
            "decide": {"recommended_proposal_id": arbitration["recommended_proposal_id"],
                       "status": phase_status},
            "act": {"status": "not_started", "requires_human_approval": True},
        }
        artifact = self.vault.store(
            f"ooda-{cycle_id}.json", json.dumps(report, ensure_ascii=False, indent=2),
            request.created_by,
        )
        cycle = OODACycle(cycle_id, request.objective, arbitration, review, artifact, request.created_by)
        cycle.phase = "act" if phase_status == "awaiting_human_decision" else "decide"
        cycle.status = phase_status
        with self._lock:
            self._cycles[cycle_id] = cycle
        return cycle.to_dict()

    def get_cycle(self, cycle_id: str) -> dict | None:
        with self._lock:
            cycle = self._cycles.get(cycle_id)
            return cycle.to_dict() if cycle else None

    def list_cycles(self) -> list[dict]:
        with self._lock:
            return [cycle.to_dict() for cycle in self._cycles.values()]

    def decide(self, cycle_id: str, approve: bool, decided_by: str) -> dict | None:
        with self._lock:
            cycle = self._cycles.get(cycle_id)
            if cycle is None:
                return None
            if cycle.status not in ("awaiting_human_decision", "blocked_pending_evidence",
                                    "requires_major_revision"):
                raise ValueError("This OODA cycle has already been decided.")
            if approve and cycle.status != "awaiting_human_decision":
                raise ValueError("Approval blocked: resolve critical evidence gaps and major findings first.")
            cycle.decision = {
                "outcome": "approved" if approve else "rejected",
                "decided_by": decided_by,
                "note": "Decision recorded; no mission execution is triggered.",
            }
            cycle.status = "approved" if approve else "rejected"
            cycle.phase = "act"
            cycle.decided_at = datetime.now(timezone.utc).isoformat()
            decision_artifact = self.vault.store(
                f"ooda-decision-{cycle.id}.json",
                json.dumps(cycle.to_dict(), ensure_ascii=False, indent=2),
                decided_by,
            )
            result = cycle.to_dict()
            result["decision_artifact"] = decision_artifact
            return result


ooda_pipeline = OODAPipeline()
