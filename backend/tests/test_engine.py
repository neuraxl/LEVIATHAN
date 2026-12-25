from app.core.engine import CoreEngine, MissionCreate, MissionStatus


def test_engine_starts_without_provider():
    engine = CoreEngine()
    health = engine.health()
    assert health["status"] == "operational"
    assert health["provider_required"] is False


def test_mission_requires_human_decision():
    engine = CoreEngine()
    mission = engine.create_mission(
        MissionCreate(title="Test mission", objective="Validate the approval gate")
    )
    assert mission.status == MissionStatus.AWAITING_APPROVAL

    approved = engine.decide(mission.id, True)
    assert approved is not None
    assert approved.status == MissionStatus.APPROVED


def test_rejected_mission_cannot_be_decided_twice():
    engine = CoreEngine()
    mission = engine.create_mission(
        MissionCreate(title="Second test", objective="Reject this mission")
    )
    engine.decide(mission.id, False)
    try:
        engine.decide(mission.id, True)
        assert False, "Expected invalid transition"
    except ValueError:
        pass
