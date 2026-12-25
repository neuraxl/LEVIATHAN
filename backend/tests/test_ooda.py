import pytest

from app.core.ooda import OODACycleRequest, OODAPipeline
from app.core.persistence import SQLiteStore
from app.core.vault import ArtifactVault


def proposal(title, **overrides):
    values = {
        "title": title, "summary": "Une solution détaillée avec périmètre et contrôles.",
        "quality": 8, "feasibility": 8, "alignment": 9, "evidence": 8,
        "risk": 2, "risks": ["Dépendance à surveiller"],
    }
    values.update(overrides)
    return values


def request(**overrides):
    values = {
        "objective": "Choisir une solution fiable pour le service",
        "proposals": [proposal("Option A"), proposal("Option B", quality=6)],
        "assumptions": ["Le service cible est disponible."],
        "claims": ["Le service répond aux exigences mesurées."],
        "evidence": ["Rapport de test reproductible"],
        "declared_risks": ["Dépendance réseau"],
    }
    values.update(overrides)
    return OODACycleRequest(**values)


def test_cycle_runs_observe_orient_decide_and_waits_for_human(tmp_path):
    store = SQLiteStore(tmp_path / "unx2.db")
    pipeline = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), store)
    cycle = pipeline.create_cycle(request())
    assert cycle["status"] == "awaiting_human_decision"
    assert cycle["phase"] == "act"
    assert cycle["execution"] == "not_started"
    assert cycle["decision"] is None
    assert pipeline.vault.verify(cycle["artifact"]["id"])["valid"] is True


def test_critical_evidence_gap_blocks_approval_but_allows_rejection(tmp_path):
    pipeline = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), SQLiteStore(tmp_path / "unx2.db"))
    cycle = pipeline.create_cycle(request(evidence=[]))
    assert cycle["status"] == "blocked_pending_evidence"
    with pytest.raises(ValueError, match="Approval blocked"):
        pipeline.decide(cycle["id"], True, "reviewer")
    rejected = pipeline.decide(cycle["id"], False, "reviewer")
    assert rejected["status"] == "rejected"


def test_major_revision_blocks_approval(tmp_path):
    pipeline = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), SQLiteStore(tmp_path / "unx2.db"))
    cycle = pipeline.create_cycle(request(assumptions=[], declared_risks=[]))
    assert cycle["status"] == "requires_major_revision"
    with pytest.raises(ValueError):
        pipeline.decide(cycle["id"], True, "reviewer")


def test_human_approval_records_decision_without_execution(tmp_path):
    database = tmp_path / "unx2.db"
    pipeline = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), SQLiteStore(database))
    cycle = pipeline.create_cycle(request())
    approved = pipeline.decide(cycle["id"], True, "human-reviewer")
    assert approved["status"] == "approved"
    assert approved["execution"] == "not_started"
    assert approved["decision"]["decided_by"] == "human-reviewer"
    assert pipeline.vault.verify(approved["decision_artifact"]["id"])["valid"] is True

    restarted = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), SQLiteStore(database))
    restored = restarted.get_cycle(cycle["id"])
    assert restored["status"] == "approved"
    assert restored["decision"]["decided_by"] == "human-reviewer"
    with pytest.raises(ValueError, match="already been decided"):
        restarted.decide(cycle["id"], False, "reviewer")


def test_unknown_cycle_returns_none(tmp_path):
    pipeline = OODAPipeline(ArtifactVault(tmp_path / "artifacts"), SQLiteStore(tmp_path / "unx2.db"))
    assert pipeline.get_cycle("missing") is None
