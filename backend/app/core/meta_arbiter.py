from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class ProposalInput(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(min_length=5, max_length=3000)
    quality: float = Field(ge=0, le=10)
    feasibility: float = Field(ge=0, le=10)
    alignment: float = Field(ge=0, le=10)
    evidence: float = Field(ge=0, le=10)
    risk: float = Field(ge=0, le=10, description="10 means highest risk")
    risks: list[str] = Field(default_factory=list, max_length=12)


class ArbitrationRequest(BaseModel):
    objective: str = Field(min_length=5, max_length=2000)
    proposals: list[ProposalInput] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def unique_titles(self):
        titles = [p.title.strip().casefold() for p in self.proposals]
        if len(titles) != len(set(titles)):
            raise ValueError("Proposal titles must be unique.")
        return self


class ScoredProposal(BaseModel):
    id: str
    title: str
    summary: str
    score: float
    dimensions: dict[str, float]
    risks: list[str]
    explanation: list[str]


WEIGHTS = {
    "quality": 0.25,
    "feasibility": 0.20,
    "alignment": 0.25,
    "evidence": 0.15,
    "risk_control": 0.15,
}


class MetaArbiter:
    """Deterministic, explainable scoring of evaluator-supplied proposal ratings.

    Scores are decision support, not objective truth or an AI model verdict.
    """

    def arbitrate(self, request: ArbitrationRequest) -> dict:
        scored: list[ScoredProposal] = []
        for proposal in request.proposals:
            dimensions = {
                "quality": proposal.quality,
                "feasibility": proposal.feasibility,
                "alignment": proposal.alignment,
                "evidence": proposal.evidence,
                "risk_control": 10 - proposal.risk,
            }
            score = round(sum(dimensions[key] * weight for key, weight in WEIGHTS.items()), 2)
            explanation = [
                f"Qualité : {proposal.quality:.1f}/10 (poids 25 %).",
                f"Faisabilité : {proposal.feasibility:.1f}/10 (poids 20 %).",
                f"Alignement avec l’objectif : {proposal.alignment:.1f}/10 (poids 25 %).",
                f"Solidité des éléments disponibles : {proposal.evidence:.1f}/10 (poids 15 %).",
                f"Maîtrise du risque : {10 - proposal.risk:.1f}/10 (poids 15 %).",
            ]
            if proposal.risks:
                explanation.append("Risques déclarés : " + "; ".join(proposal.risks))
            scored.append(ScoredProposal(
                id=str(uuid4()),
                title=proposal.title,
                summary=proposal.summary,
                score=score,
                dimensions=dimensions,
                risks=proposal.risks,
                explanation=explanation,
            ))

        # Stable tie-break: title, then generated id. No hidden provider preference.
        ranked = sorted(scored, key=lambda item: (-item.score, item.title.casefold()))
        return {
            "objective": request.objective,
            "method": "weighted-transparent-v1",
            "weights": WEIGHTS,
            "proposal_count": len(ranked),
            "ranking": [item.model_dump() for item in ranked],
            "recommended_proposal_id": ranked[0].id,
            "decision_status": "awaiting_human_decision",
            "disclaimer": (
                "Classement d'aide à la décision fondé sur les notes fournies. "
                "Il ne constitue ni une vérité objective ni une approbation automatique."
            ),
        }


meta_arbiter = MetaArbiter()
