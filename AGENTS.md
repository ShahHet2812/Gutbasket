# AGENTS.md

Context and rules for AI coding agents working in this repo.

## What this is

This is a take-home for Gutbasket's fictional coffee brand "Daily Brew".

- **Brew Buddy** (Part B) is a customer FAQ assistant. It must answer only from `kb/`, never give medical advice, and be measurably cheaper than the starter `backend/baseline.py`.
- **Support console** (Part C) is an internal "Where is my order?" tool: search orders, suggest editable ticket replies, and flag delayed shipments and repeat tickets.

## Layout

- `backend/`: FastAPI, SQLAlchemy 2 and SQLite. Python 3.12.
  - `app/api/routes/` handles HTTP only. Business logic lives in `app/services/` and SQL in `app/repositories/`.
  - `app/services/ai/` is Brew Buddy: retrieval, intents, prompts, providers, cache, pricing and evaluation.
  - `baseline.py` is the assignment's starter code. Keep its behaviour (whole KB in the prompt, one LLM call per question). Only plumbing changes are allowed.
  - `scripts/generate_data.py` writes `data/*.csv` deterministically (fixed seed). Never hand-edit the CSVs.
- `frontend/`: React 18, TypeScript, Vite, Tailwind v4, TanStack Query and React Router.
  - Server state goes through `src/hooks/queries.ts` and the API client `src/services/api.ts`.
  - Reuse the components in `src/components/ui.tsx` and `badges.tsx` before adding new ones.
- `kb/`: one JSON file per entry (`id`, `topic`, `title`, `text`, `keywords`). `kb-001`…`kb-005` are the assignment originals and must stay verbatim.
- `eval/`: `questions.txt` (exactly 15), `expected.md` (rubric) and the `evaluation.py` CLI.
- `results/`: written by the evaluation only. Never edit these files by hand.
- `config/model_pricing.json`: per-million-token prices.

## How to run and check

```bash
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload            # API on :8000
pytest                                   # must stay green
ruff check . && ruff format --check . && mypy app baseline.py scripts

cd frontend
npm run dev                              # UI on :5173, proxies /api
npm test && npm run lint && npm run typecheck
npm run test:e2e                         # starts its own backend (:8011, temp SQLite file, mock LLM) and UI (:5174)
```

Run the relevant tests after every change, and report the actual pass/fail counts.

## Conventions

- Backend:
  - Type hints everywhere, and Pydantic schemas for every request and response.
  - Raise the `AppError` subclasses from `app/core/errors.py`. Never return ad-hoc error dicts.
  - Inject time through the `Clock` (`app/utils/clock.py`). Never call `datetime.now()` in business logic.
  - The delayed rule has a SQL version and a Python version. Change both, and keep `test_flags.py` consistent.
- Frontend:
  - Use accessible names: label every input and give icon-only buttons an `aria-label`.
  - Pages must work at 375–1440 px without horizontal overflow.
  - Use Lucide icons.
- Tests use the fixture data in `backend/tests/conftest.py` and a fixed clock (`NOW`).

## Hard rules

- **Never fabricate numbers.** Token counts come from the provider's usage fields. The mock provider's counts are estimates and must be labelled `estimated`. Do not write results, costs or grades by hand. Do not call a mock run a benchmark.
- **Never commit secrets.** Keys live only in `backend/.env` (git-ignored). Don't print or log keys, put them in URLs, or send them to the frontend.
- **Never log customer data.** No phone numbers or chat text in logs. Log the path without the query string, and a hash of the question.
- **Order-status and off-topic questions must not call the LLM.** Medical questions must include `kb-003` and fall back to the fixed safe message if the provider fails.
- **The support tool never sends messages.** Replies are suggestions that the agent copies.
- Use fictional data only.
- Do not kill processes you didn't start (another service may be on port 8000).
