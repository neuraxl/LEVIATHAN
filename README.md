# UNX2 Ω — Core Engine

UNX2 is being built as a standalone-first, provider-neutral orchestration core.

## Implemented in this branch
- FastAPI service with health and capability endpoints.
- Mission registry with an explicit human-approval gate.
- Local artifact vault with SHA-256 integrity metadata.
- META-ARBITER Ω v1: transparent weighted comparison of 2–8 proposals.
- RED TEAM Ω v1: deterministic review rules for assumptions, evidence gaps, absolute claims, and undeclared risks.
- UNX2 OODA Ω v1: end-to-end deterministic pipeline linking arbitration, red-team review, human decision, and SHA-256 audit artifacts.
- SQLite persistence v1: durable mission, OODA cycle, and decision records; configurable with `UNX2_DATABASE_PATH`.
- GitHub Actions workflow for backend pytest.

## API entry points
- `GET /health`
- `GET /api/v1/system`
- `POST /api/v1/missions`
- `POST /api/v1/arbitrations`
- `POST /api/v1/red-team/reviews`
- `POST /api/v1/ooda/cycles` — create an OODA cycle.
- `GET /api/v1/ooda/cycles` and `GET /api/v1/ooda/cycles/{cycle_id}` — inspect cycles.
- `POST /api/v1/ooda/cycles/{cycle_id}/decision` — record explicit human approval/rejection; does not execute a mission.
- `POST /api/v1/artifacts`

## Run locally
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the API.

## Status honesty
This branch is an engineering prototype, not a production SaaS release. The modules above are implemented in source, but must pass CI and runtime validation before being considered verified. RED TEAM v1 uses explicit deterministic rules; it does not semantically understand proposals and does not prove claims true or false. META-ARBITER scores evaluator-supplied ratings and is decision support, not an objective verdict.

PostgreSQL migration, authentication, multi-tenancy, billing, external AI adapters, advanced semantic review, a graphical OODA workflow, and production hardening remain future work. Structured mission and OODA records persist in SQLite; reports and decision records are stored in the local file-backed vault.

## Design principles
1. The core boots without AI provider credentials.
2. Consequential actions require an explicit human approval step.
3. Provider adapters are optional interfaces, never hard-coded dependencies.
4. Artifact integrity is verifiable using SHA-256.
5. Automated findings are review prompts, not automatic rejection or approval.
