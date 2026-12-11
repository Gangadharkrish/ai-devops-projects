# AI Kubernetes Agent: app

Prompt 01 (project setup) is done: a FastAPI backend, a Next.js frontend and Docker.
Kubernetes and AI logic are placeholders and come in prompts 02 and 03.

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
  api/             HTTP routes (GET /health)
  models/          Pydantic response models
  kubernetes/      kubectl investigation (prompt 02, placeholders)
  ai/              OpenRouter reasoning (prompt 03): prompt builder, LLM client, analyzer
  services/        ties investigation and AI together (placeholder)
frontend/src/
  app/             Next.js pages, layout, React Query provider
  components/      UI pieces
  services/        Axios API client
  hooks/           React Query hooks
  types/           TypeScript types for API responses
```
