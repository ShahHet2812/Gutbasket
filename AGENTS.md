# AGENTS.md

Context and rules for AI coding agents working in this repo.

## What this is

This is a take-home for Gutbasket's fictional coffee brand "Daily Brew".

- **Brew Buddy** (Part B) is a customer FAQ assistant. It must answer only from `kb/`, never give medical advice, and be measurably cheaper than the starter `backend/baseline.py`.
- **Support console** (Part C) is an internal "Where is my order?" tool: search orders, suggest editable ticket replies, and flag delayed shipments and repeat tickets.

## Layout

- `backend/`: FastAPI, SQLAlchemy 2 with SQLite for the demo and PostgreSQL for shared state. Python 3.12.
  - `app/api/routes/` handles HTTP only. Business logic lives in `app/services/` and SQL in `app/repositories/`.
  - `app/core/`: settings (`APP_ENV` demo/test/production), staff auth (gateway headers, agent/admin roles), JSON logging, errors, rate limit, metrics.
  - `app/services/ai/` is Brew Buddy: retrieval, intents, prompts, providers, cache, pricing, spend guard and evaluation.
  - `migrations/` (Alembic) and `scripts/db.py` (status, upgrade with backup, downgrade, backup, restore, seed, expire-runtime). Schema changes need a new revision; never edit an applied one.
  - `baseline.py` is the assignment's starter code. Keep its behaviour (whole KB in the prompt, one LLM call per question). Only plumbing changes are allowed.
  - `scripts/generate_data.py` writes `data/*.csv` deterministically (fixed seed). Never hand-edit the CSVs.
- `frontend/`: React 18, TypeScript, Vite, Tailwind v4, TanStack Query and React Router.
  - Server state goes through `src/hooks/queries.ts` and the API client `src/services/api.ts`; types in `src/types/api.ts` mirror the backend schemas.
  - Reuse `src/components/ui.tsx`, `styles.ts` and `badges.tsx` before adding components. Colours come from the semantic tokens in `src/index.css`.
- `kb/`: one JSON file per entry (`id`, `topic`, `title`, `text`, `keywords`), 20 entries. `kb-001`…`kb-005` are the assignment originals and must stay verbatim. `baseline.py` reads every file here, so fixtures go in `backend/tests/fixtures/`.
- `eval/`: `questions.txt` (exactly 15), `expected.md` (rubric) and the `evaluation.py` CLI.
- `results/`: written by the evaluation only. Never edit these files by hand.
- `config/model_pricing.json`: per-million-token prices and FX, each with a source and a check date.
- `docs/IMPLEMENTATION_STATUS.md`: the resume point. Record changed paths, commands, observed results and the next action there. `docs/RUNBOOK.md`: operations.

## How to run and check

```bash
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload            # API on :8000
pytest                                   # must stay green
# Integration only with a disposable PostgreSQL brew_test database in TEST_POSTGRES_URL
# pip install -r requirements-postgres.txt && python -m pytest integration
ruff check . && ruff format --check . && mypy app baseline.py scripts

cd frontend
npm run dev                              # UI on :5173, proxies /api
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
npm run test:e2e                         # starts its own backend (:8011, temp SQLite file, mock LLM) and UI (:5174)
SCREENSHOTS=1 npm run test:e2e           # also rewrites docs/screenshots and docs/evidence/after
```

Run the relevant tests after every change, and report the actual pass/fail/skip counts. CI (`.github/workflows/ci.yml`) runs the same commands.

## Conventions

- Backend:
  - Type hints everywhere, and Pydantic schemas for every request and response.
  - Raise the `AppError` subclasses from `app/core/errors.py`. Never return ad-hoc error dicts.
  - Inject time through the `Clock` (`app/utils/clock.py`). Never call `datetime.now()` in business logic. Business time is India time; the API returns `+05:30`.
  - The delayed rule (shipped, known `shipped_at`, more than N days) has a SQL version and a Python version. Change both, and keep `test_flags.py` consistent. Never guess a dispatch date from `created_at`.
  - Lists use keyset cursors (`CursorPage`), never `OFFSET`. Every dashboard count must equal the total of the list it links to.
- Frontend:
  - Use accessible names: label every input and give icon-only buttons an `aria-label`.
  - Pages must work at 320–1440 px without horizontal overflow; controls are at least 44 px; focus stays visible.
  - Show missing data as "Unavailable" with a reason, never as 0 or a blank.
  - Use Lucide icons.
- Tests use the fixture data in `backend/tests/conftest.py` and a fixed clock (`NOW`).

## Hard rules

- **Never fabricate numbers.** Token counts come from the provider's usage fields. The mock provider's counts are estimates and must be labelled `estimated`. Do not write results, costs or grades by hand. Do not call a mock run a benchmark.
- **Never commit secrets.** Keys live only in `backend/.env` (git-ignored). Don't print or log keys, put them in URLs, or send them to the frontend.
- **Never log customer data.** No phone numbers, order IDs or chat text in logs. Log route templates (`/api/orders/{order_id}`), never paths or query strings, and the message length, not its text.
- **Order-status, medical and off-topic questions must not call the LLM.** Medical questions get the fixed referral citing `kb-003`.
- **No paid calls without the user's authorisation and a spend limit.** Live evaluation is CLI-only (`--max-spend-inr`, `--yes`).
- **The support tool never sends messages.** Replies are suggestions that the agent copies.
- **Never mark an item verified without running it.** Ledger states: Verified, Failed, Awaiting candidate, Awaiting environment, Not applicable.
- Use fictional data only. Run destructive tests (reset, downgrade, restore, benchmarks) only on throwaway databases; never touch `backend/daily_brew.db` or `results/` from tests.
- Work locally: do not push, deploy, publish or send anything without the user's say-so.
- Do not kill processes you didn't start (another service may be on port 8000).
- `playwright.config.ts` is loaded again by every worker process: anything with side effects there must run in the main process only (`TEST_WORKER_INDEX` unset).
