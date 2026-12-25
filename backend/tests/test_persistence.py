from datetime import datetime, timezone

from app.core.engine import CoreEngine, MissionCreate
from app.core.persistence import SQLiteStore


def test_missions_survive_engine_restart(tmp_path):
    database = tmp_path / "unx2.db"
    first = CoreEngine(SQLiteStore(database))
    created = first.create_mission(MissionCreate(
        title="Mission durable", objective="Conserver cette mission après redémarrage"
    ))

    second = CoreEngine(SQLiteStore(database))
    restored = second.get_mission(created.id)
    assert restored is not None
    assert restored.title == "Mission durable"
    assert restored.status.value == "awaiting_approval"


def test_store_updates_records_and_lists_by_collection(tmp_path):
    store = SQLiteStore(tmp_path / "records.db")
    store.put("demo", "one", {"state": "draft"})
    store.put("demo", "one", {"state": "approved"})
    store.put("other", "two", {"state": "isolated"})

    assert store.get("demo", "one") == {"state": "approved"}
    assert store.list("demo") == [{"state": "approved"}]
    assert store.health()["status"] == "connected"
