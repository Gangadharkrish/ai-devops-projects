# AI Kubernetes Agent: app

A FastAPI backend, a Next.js dashboard and Docker. Prompts 01-04 are done:
Kubernetes investigation, AI diagnosis (OpenRouter), realtime progress (SSE)
and investigation history (SQLite).

API:
- `GET  /health`
- `POST /investigate` evidence + AI diagnosis as one JSON response
- `GET  /investigate/stream?namespace=demo` the same, as Server-Sent Events (progress steps, then `diagnosis`)
- `GET  /history` the 20 most recent investigations (stored in `backend/data/investigations.db`)

## Run with Docker

```bash
cp backend/.env.example backend/.env   # then add your OPENROUTER_API_KEY
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend health: http://localhost:8000/health
- API docs: http://localhost:8000/docs

## Run without Docker

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload    # http://localhost:8000
pytest                           # run the tests

# frontend (in a second terminal)
cd frontend
cp .env.example .env.local
npm install
npm run dev                      # http://localhost:3000
```

## Layout

```text
backend/app/
  main.py          FastAPI app, CORS, startup
  core/            settings (env vars) and logging
  api/             HTTP routes (/health, /investigate, /investigate/stream, /history)
  db/              SQLite history (SQLAlchemy)
  models/          Pydantic response models
  kubernetes/      kubectl investigation (prompt 02, placeholders)
  ai/              OpenRouter reasoning (prompt 03): prompt builder, LLM client, analyzer
  services/        investigation, diagnosis, SSE stream and history services
frontend/src/
  app/             Next.js pages, layout, React Query provider
  components/      UI pieces
  services/        Axios API client
  hooks/           React Query hooks
  types/           TypeScript types for API responses
```
