from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core.engine import CoreEngine, MissionCreate, engine
from app.core.meta_arbiter import ArbitrationRequest, meta_arbiter
from app.core.red_team import RedTeamRequest, red_team
from app.core.vault import ArtifactVault

app = FastAPI(
    title="UNX2 Ω CORE ENGINE",
    version="0.1.0",
    description="Provider-neutral orchestration core with human approval gates.",
)
vault = ArtifactVault()


class DecisionRequest(BaseModel):
    approve: bool


class ArtifactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1)
    author: str = Field(default="local-user", min_length=1, max_length=120)


@app.get("/health")
def health():
    return engine.health()


@app.get("/api/v1/system")
def system_status():
    return {
        "name": "UNX2 Ω",
        "version": "0.1.0",
        "mode": "standalone-first",
        "provider_adapters": [],
        "approval_required": True,
        "modules": {
            "core_engine": "implemented",
            "mission_control": "basic",
            "artifact_vault": "implemented-local",
            "meta_arbiter": "implemented-scoring-v1",
            "red_team": "implemented-rules-v1",
            "external_ai_connectors": "planned",
            "multi_tenant_auth": "planned",
        },
    }


@app.post("/api/v1/missions", status_code=201)
def create_mission(payload: MissionCreate):
    return engine.create_mission(payload)


@app.get("/api/v1/missions")
def list_missions():
    return engine.list_missions()


@app.get("/api/v1/missions/{mission_id}")
def get_mission(mission_id: str):
    mission = engine.get_mission(mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found")
    return mission


@app.post("/api/v1/missions/{mission_id}/decision")
def decide_mission(mission_id: str, request: DecisionRequest):
    try:
        mission = engine.decide(mission_id, request.approve)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found")
    return mission


@app.post("/api/v1/artifacts", status_code=201)
def store_artifact(payload: ArtifactCreate):
    return vault.store(payload.name, payload.content, payload.author)


@app.get("/api/v1/artifacts/{artifact_id}/verify")
def verify_artifact(artifact_id: str):
    try:
        return vault.verify(artifact_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Artifact not found") from exc


@app.post("/api/v1/arbitrations", status_code=200)
def arbitrate(payload: ArbitrationRequest):
    return meta_arbiter.arbitrate(payload)


@app.post("/api/v1/red-team/reviews", status_code=200)
def red_team_review(payload: RedTeamRequest):
    return red_team.review(payload)


# Serve the dashboard from the same origin as the API.
# Local checkout: repository/frontend; container: /frontend.
_repo_frontend = Path(__file__).resolve().parents[2] / "frontend"
_backend_frontend = Path(__file__).resolve().parents[1] / "frontend"
_frontend_dir = _repo_frontend if _repo_frontend.exists() else _backend_frontend
if (_frontend_dir / "control-center").exists():
    app.mount("/", StaticFiles(directory=_frontend_dir / "control-center", html=True), name="control-center")
