# UNX2 Ω — Core Engine

UNX2 is being built as a standalone-first, provider-neutral orchestration core.

## Sprint 001 scope
- FastAPI service with health and capability endpoints.
- Mission registry and explicit human-approval state.
- Provider-independent engine; external model providers are not required to boot.
- Local artifact vault with SHA-256 integrity metadata.
- Automated tests for core behavior.

## Run locally
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the API.

## Status honesty
This branch is an initial implementation, not a production SaaS release. The API and local filesystem vault are implemented in source; tests must be run in a real environment. Authentication, multi-tenant database persistence, billing, external AI adapters, deployment hardening, and a production UI remain future work.

## Design principles
1. The core boots without any AI provider credentials.
2. Consequential actions require an explicit approval state.
3. Provider adapters are optional interfaces, never hard-coded dependencies.
4. Artifact integrity is verifiable using SHA-256.
