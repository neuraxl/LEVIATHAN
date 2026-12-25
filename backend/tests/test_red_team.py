import pytest
from pydantic import ValidationError

from app.core.red_team import RedTeam, RedTeamRequest


def make_request(**overrides):
    values = {
        "target_title": "Architecture proposée",
        "objective": "Évaluer la robustesse de cette architecture",
        "proposal": "Cette architecture décrit un service avec ses dépendances, ses limites et ses contrôles opérationnels.",
        "assumptions": ["Le service sera disponible dans la région cible."],
        "claims": ["Le déploiement est garanti sans interruption."],
        "evidence": ["Rapport de test de charge v1"],
        "declared_risks": ["Dépendance réseau"],
    }
    values.update(overrides)
    return RedTeamRequest(**values)


def test_flags_absolute_claim_and_requires_human_review():
    result = RedTeam().review(make_request())
    assert any(f["category"] == "claim_strength" for f in result["findings"])
    assert result["approval_status"] == "human_review_required"


def test_missing_evidence_is_critical():
    result = RedTeam().review(make_request(evidence=[]))
    assert result["posture"] == "blocked_pending_evidence"
    assert result["severity_counts"]["critical"] == 1


def test_missing_assumptions_and_risks_are_flagged():
    result = RedTeam().review(make_request(assumptions=[], declared_risks=[]))
    categories = {f["category"] for f in result["findings"]}
    assert "assumptions" in categories
    assert "risk_register" in categories


def test_rejects_blank_evidence_entries():
    with pytest.raises(ValidationError):
        make_request(evidence=["   "])


def test_findings_do_not_claim_proof_of_falsehood():
    result = RedTeam().review(make_request())
    assert any("pas la preuve" in limitation for limitation in result["limitations"])
