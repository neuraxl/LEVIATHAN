from pathlib import Path

from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core.engine import CoreEngine, MissionCreate, engine
from app.core.identity import AuthenticationError, IdentityService
from app.core.meta_arbiter import ArbitrationRequest, meta_arbiter
from app.core.ooda import OODACycleRequest, ooda_pipeline
from app.core.persistence import default_store
from app.core.red_team import RedTeamRequest, red_team
from app.core.vault import ArtifactVault

app = FastAPI(
    title="UNX2 Ω CORE ENGINE",
    version="0.1.0",
    description="Provider-neutral orchestration core with human approval gates.",
)
vault = ArtifactVault()
identity = IdentityService(default_store)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def _bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    return authorization.split(" ", 1)[1].strip()


@app.post("/api/v1/auth/login")
def login(payload: LoginRequest):
    try:
        return identity.login(payload.email, payload.password)
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/api/v1/auth/me")
def current_identity(authorization: str | None = Header(default=None)):
    try:
        return identity.authenticate(_bearer_token(authorization))
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/v1/auth/logout", status_code=204)
def logout(authorization: str | None = Header(default=None)):
    identity.logout(_bearer_token(authorization))
    return None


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
            "core_engine": "implemented-sqlite",
            "mission_control": "basic-persistent",
            "artifact_vault": "implemented-local",
            "meta_arbiter": "implemented-scoring-v1",
            "red_team": "implemented-rules-v1",
            "memory_persistence": "implemented-sqlite-v1",
            "external_ai_connectors": "planned",
            "identity_sessions": "implemented-pbkdf2-revocable-bearer-v1",
            "organization_memberships": "implemented-foundation-v1",
            "tenant_data_enforcement": "planned-sprint-007",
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


class OODADecisionRequest(BaseModel):
    approve: bool
    decided_by: str = Field(default="local-user", min_length=1, max_length=120)


@app.post("/api/v1/ooda/cycles", status_code=201)
def create_ooda_cycle(payload: OODACycleRequest):
    return ooda_pipeline.create_cycle(payload)


@app.get("/api/v1/ooda/cycles")
def list_ooda_cycles():
    return ooda_pipeline.list_cycles()


@app.get("/api/v1/ooda/cycles/{cycle_id}")
def get_ooda_cycle(cycle_id: str):
    cycle = ooda_pipeline.get_cycle(cycle_id)
    if cycle is None:
        raise HTTPException(status_code=404, detail="OODA cycle not found")
    return cycle


@app.post("/api/v1/ooda/cycles/{cycle_id}/decision")
def decide_ooda_cycle(cycle_id: str, request: OODADecisionRequest):
    try:
        result = ooda_pipeline.decide(cycle_id, request.approve, request.decided_by)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="OODA cycle not found")
    return result


# Serve the dashboard from the same origin as the API.
# Local checkout: repository/frontend; container: /frontend.
_repo_frontend = Path(__file__).resolve().parents[2] / "frontend"
_backend_frontend = Path(__file__).resolve().parents[1] / "frontend"
_frontend_dir = _repo_frontend if _repo_frontend.exists() else _backend_frontend
if (_frontend_dir / "control-center").exists():
    app.mount("/", StaticFiles(directory=_frontend_dir / "control-center", html=True), name="control-center")
