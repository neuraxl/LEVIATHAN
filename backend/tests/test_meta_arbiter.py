import pytest
from pydantic import ValidationError

from app.core.meta_arbiter import ArbitrationRequest, MetaArbiter


def proposal(title="Option A", **overrides):
    values = {
        "title": title,
        "summary": "Une proposition suffisamment détaillée.",
        "quality": 8,
        "feasibility": 7,
        "alignment": 9,
        "evidence": 6,
        "risk": 2,
        "risks": ["Dépendance à confirmer"],
    }
    values.update(overrides)
    return values


def test_ranks_proposals_with_explanations_and_human_gate():
    request = ArbitrationRequest(objective="Choisir une architecture durable", proposals=[
        proposal("Option A"),
        proposal("Option B", quality=6, feasibility=6, alignment=6, evidence=5, risk=7),
    ])
    result = MetaArbiter().arbitrate(request)
    assert result["proposal_count"] == 2
    assert result["ranking"][0]["title"] == "Option A"
    assert len(result["ranking"][0]["explanation"]) >= 5
    assert result["decision_status"] == "awaiting_human_decision"
    assert "pas une vérité objective" in result["disclaimer"]


def test_rejects_more_than_eight_proposals():
    with pytest.raises(ValidationError):
        ArbitrationRequest(objective="Comparer des solutions", proposals=[
            proposal(f"Option {i}") for i in range(9)
        ])


def test_rejects_scores_outside_zero_to_ten():
    with pytest.raises(ValidationError):
        ArbitrationRequest(objective="Comparer des solutions", proposals=[
            proposal("Option A", quality=11), proposal("Option B")
        ])


def test_same_inputs_produce_same_scores():
    request = ArbitrationRequest(objective="Comparer des solutions", proposals=[
        proposal("Option A"), proposal("Option B", quality=9)
    ])
    arbiter = MetaArbiter()
    first = arbiter.arbitrate(request)
    second = arbiter.arbitrate(request)
    assert [p["score"] for p in first["ranking"]] == [p["score"] for p in second["ranking"]]
