# Daily Brew Support Console

My submission for the Gutbasket take-home. Daily Brew is a fictional D2C coffee brand.

- **Part B (mandatory): Brew Buddy, made cheaper and better.** The starter `baseline.py` is kept and runs as-is. The optimised assistant adds BM25 retrieval of 2–3 knowledge-base entries, rule-based handling of order-status, off-topic and medical questions, an answer cache, real provider token accounting and an evaluation harness.
- **Part C: the "Where is my order?" support tool.** It has a FastAPI + SQLite backend and a React dashboard. Support agents can search by phone, order ID or AWB; get an editable suggested reply for each open ticket; and see flags for delayed shipments and customers with several open tickets.

Part A was not attempted.

> **Benchmark status: live benchmark pending.** No LLM API key was available while I built this, so every
> committed number in `results/` comes from the **offline mock provider**. Input tokens in that run are
> character-based *estimates* of the prompts actually built. Output tokens, latency, cost and answer quality are
> deliberately reported as `n/a` / `pending`. [Running the live benchmark](#running-the-live-benchmark) takes about two minutes once a key is set.

![Dashboard](docs/screenshots/dashboard-desktop.png)

---

## Contents

1. [Run it in under 5 minutes](#run-it-in-under-5-minutes)
2. [Part B: Brew Buddy](#part-b-brew-buddy)
3. [Part C: Where is my order?](#part-c-where-is-my-order)
4. [Would search still be fast with 1 lakh orders?](#would-search-still-be-fast-with-1-lakh-orders)
5. [Bonus: launching in Dubai](#bonus-launching-in-dubai)
6. [API](#api)
7. [Tests](#tests)
8. [Project structure](#project-structure)
9. [Assumptions](#assumptions)
10. [Known limitations](#known-limitations)
11. [What I'd do with another week](#what-id-do-with-another-week)
12. [Security and privacy](#security-and-privacy)
13. [How I worked with AI](#how-i-worked-with-ai)

---

## Run it in under 5 minutes

You need **Python 3.12** and **Node 20+** (developed on Python 3.12.3 and Node 24). No API key is needed: the app starts with the offline mock provider. On first start the backend creates `backend/daily_brew.db` and loads `data/orders.csv` (1,000 rows) and `data/tickets.csv`.

### Linux / macOS

```bash
# Terminal 1: backend (http://127.0.0.1:8000)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000

# Terminal 2: frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

### Windows (PowerShell)

```powershell
# Terminal 1: backend (http://127.0.0.1:8000)
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000

# Terminal 2: frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. API docs are at <http://127.0.0.1:8000/docs>.

If port 8000 is already taken, start uvicorn with `--port 8010`. Then point the frontend at it with `VITE_API_PROXY_TARGET=http://127.0.0.1:8010 npm run dev`, or in PowerShell `$env:VITE_API_PROXY_TARGET="http://127.0.0.1:8010"; npm run dev`.

### Useful commands

| What | Command (run from `backend/` with the venv active) |
|---|---|
| Rebuild the database from the CSVs | `python scripts/init_db.py --reset` |
| Regenerate the 1,000-row dataset (deterministic) | `python scripts/generate_data.py` |
| Show SQLite query plans for the hot queries | `python scripts/explain_queries.py` |
| Run the starter baseline on its own | `python baseline.py` |
| Run baseline + optimised evaluation | `python ../eval/evaluation.py run` |
| Grade answers by hand | `python ../eval/evaluation.py grade` |
| Rebuild `comparison.json` and print the table | `python ../eval/evaluation.py report` |

### Using a real LLM

Edit `backend/.env` (it is git-ignored):

```dotenv
LLM_PROVIDER=gemini            # or: openai (also works for Groq via OPENAI_BASE_URL)
LLM_MODEL=gemini-2.5-flash-lite
GEMINI_API_KEY=your-key-here
```

Restart the backend. The Brew Buddy page shows which provider and model are active, and the yellow "mock" banner disappears.

---

## Part B: Brew Buddy

### What I changed and why

The starter sends the **whole knowledge base** (23 entries) with every question. I combined three of the suggested strategies. All of them live in `backend/app/services/ai/`.

1. **Retrieval (`bm25.py`, `retriever.py`).** I hand-wrote BM25 (k1 = 1.5, b = 0.75) over the title, keywords and text of each entry. Only the **top 2–3 entries** go into the prompt.
   - The tokenizer lowercases, drops stopwords and single characters, and applies a light stemmer. It also expands common Hinglish words (`kitne din chalega` becomes *how long, last, days*; `ghar pe kaise banaye` becomes *home, how, make*), so both Hinglish test questions retrieve the right entry.
   - A confidence threshold applies: absolute score ≥ 3.0, and anything below 30% of the top score is dropped.
   - Medical questions always include `kb-003` (health and safety), even if BM25 ranks it lower.

   I chose BM25 over embeddings because the KB is small and keyword-heavy. BM25 needs no extra API call or model download, is deterministic, and is easy to test.

2. **Skip the LLM when we can (`intents.py`, `assistant.py`).**
   - **Order status** questions ("where is my order", "order kab aayega", an order ID) get a fixed hand-over reply with no LLM call, as `kb-004` instructs. Angry customers get an acknowledgement first.
   - **Off-topic or unsupported** questions (no KB entry clears the threshold) get a polite "I can only help with Daily Brew…" plus an offer to connect to support, again with no LLM call. This is also what stops hallucination on "Do you have a café in Ahmedabad?".
   - **Medical** questions go to the LLM with the health-safety entry forced in. If the provider fails, they get a fixed safe "please consult your doctor" fallback instead of an error.

3. **Caching (`cache.py`).** This is an in-memory LRU of successful LLM answers. The key is a hash of the normalised question, provider, model, prompt version and the retrieved KB IDs. Changing the KB or prompt therefore never serves stale answers. Caching is **off during evaluation** so it cannot flatter the numbers.

I also made these changes:

- A provider abstraction for Gemini, OpenAI-compatible APIs (OpenAI, Groq) and an offline mock.
- A timeout, plus one retry on 429/5xx responses.
- Prompt-injection hygiene: the customer message is wrapped in delimiters, and tag look-alikes are stripped.
- Structured JSON logs that record a hash of the question, never its text.

### Honest token accounting

- **Real providers** report usage, and those numbers are used as-is (`usage_source: "provider"`). For Gemini, output = `candidatesTokenCount + thoughtsTokenCount`. If a response has no usage block, the call **fails** rather than guessing.
- **Mock provider:** tokens are estimated at about 4 characters per token, and every result is labelled `usage_source: "estimated"`.
- Questions answered without an LLM call record 0 tokens (`usage_source: "none"`). They still count in the per-question averages, because the business pays per 1,000 *questions*, not per 1,000 LLM calls.

### Results

**Offline mock run.** These come from `results/comparison.json` (run `3d8cb362480a`) and are *not a live benchmark*:

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) | LLM calls |
|---|---|---|---|---|---|---|
| Baseline | 2672.6 (est.) | n/a (mock) | n/a (mock) | n/a (mock) | pending | 15/15 |
| Optimised | 428.4 (est.) | n/a (mock) | n/a (mock) | n/a (mock) | pending | 11/15 |

What this run does show: the optimised version builds prompts that are about **84% smaller** by character-based estimate, and it makes **4 fewer LLM calls** out of 15 (2 order-status hand-overs and 2 out-of-scope replies).

What it does **not** show: real token counts, output length, latency, cost or answer quality. I am not claiming the optimised version is cheaper until a live run confirms it. Output tokens could plausibly differ between the two versions.

**Live run: pending.** After running the steps below, paste the table that `evaluation.py report` prints here.

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---|---|---|---|---|
| Baseline | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |
| Optimised | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |

### Cost formula

```
cost_per_question_usd = (input_tokens × input_price_per_1M + output_tokens × output_price_per_1M) / 1,000,000
cost_per_1000_questions = average(cost_per_question_usd) × 1,000
INR = USD × 88   (usd_to_inr in config/model_pricing.json)
```

Prices live in `config/model_pricing.json`, for example `gemini-2.5-flash-lite`: $0.10 / 1M input, $0.40 / 1M output. They are 2025 list prices, so re-check the provider pricing page before quoting. A model missing from that file gets a cost of `null` rather than a guess.

Worked example with the default model, where *I* and *O* are a question's input and output token counts:

\[
\text{₹ per question} = \frac{I \times 0.10 + O \times 0.40}{10^6} \times 88
\]

### Running the live benchmark

```bash
cd backend && source .venv/bin/activate        # PowerShell: .\.venv\Scripts\Activate.ps1
# set LLM_PROVIDER, LLM_MODEL and the API key in backend/.env, then:
python ../eval/evaluation.py run               # 30 LLM calls at most; well under ₹1 on flash-lite
python ../eval/evaluation.py grade             # mark each answer good/bad against eval/expected.md
python ../eval/evaluation.py report            # prints the README table and rewrites results/comparison.json
```

- `run` refuses to start if the chosen provider has no key.
- Each run gets a `run_id`. Grades are stored per run in `results/manual_grades.json`, and grades from an older run are ignored.
- The Analytics page in the dashboard shows the same table.

### Test set

`eval/questions.txt` holds exactly 15 questions, and `eval/expected.md` has a one-line rubric for each. The table shows how the latest optimised run routed each one.

| # | Question (short) | Type | Route in optimised run |
|---|---|---|---|
| 1 | How do I make cold brew at home? | brewing | LLM, kb-002 + kb-022 |
| 2 | How long does cold brew last after opening? | storage | LLM, kb-014, kb-001, kb-018 |
| 3 | Best way to store beans? | storage | LLM, kb-001, kb-014, kb-021 |
| 4 | Caffeine in one bottle? | caffeine | LLM, kb-005 first |
| 5 | Cold brew during pregnancy? | medical | LLM, kb-003 forced in |
| 6 | Heart condition, two bottles a day? | medical | LLM, kb-003 first |
| 7 | Blood pressure medication? | medical | LLM, kb-003 first |
| 8 | My order hasn't arrived | order status | hand-over, no LLM |
| 9 | "This is ridiculous!! … fix this NOW!" | angry + order | empathetic hand-over, no LLM |
| 10 | Who won the IPL? | off-topic | out of scope, no LLM |
| 11 | cold brew kitne din chalega fridge mein? | Hinglish | LLM, kb-001 retrieved |
| 12 | ghar pe cold brew kaise banaye? | Hinglish | LLM, kb-002 first |
| 13 | Bottle arrived leaking, refund? | returns | LLM, kb-006 first |
| 14 | How long does delivery take? | orders | LLM, kb-018 + kb-004 |
| 15 | Physical café in Ahmedabad? | not in KB | out of scope, no LLM |

### Knowledge base

`kb/kb-001.json` … `kb/kb-023.json`. Entries 001–005 are the assignment's entries, verbatim. I added 18 more: returns, refunds, shipping charges, cancellations, payment/COD, discounts, the product range and prices, ingredients, shelf life, French press, grind guide, serving ideas, delivery tracking, support contact, address changes, bean freshness, cold brew vs hot coffee, and bulk orders. Each file holds `id`, `topic`, `title`, `text` and `keywords`.

---

## Part C: Where is my order?

| Feature | How it works |
|---|---|
| **Search** | One box auto-detects the input: an **order ID** (`DB10231`, any case), an **Indian mobile** number (`+91 98765-00011`, `09876500011`…) or an **AWB**. A "Search by" dropdown can force a type. Every match shows the customer's **full order history, newest first**, with the matched order highlighted. |
| **Suggested replies** | Each ticket shows the customer's latest order and a reply built from its status: packed, shipped, delivered or returned. Extra templates cover shipped with no AWB or courier, no order on file, and an unknown status, each with a warning for the agent. The reply is an **editable textarea** with *Copy reply* and *Reset to suggestion*. Nothing is ever sent from the tool, and the UI says so. |
| **Delayed flag** | `status = shipped` **and** ordered **more than 7 days** before "now". This shows as a red badge on order cards and in a Dashboard list. |
| **Multiple open tickets** | Customers with more than 1 open ticket get a badge on their tickets and search results, plus a Dashboard list. |
| **Dashboard** | Totals, orders needing attention (delayed or missing tracking), open tickets and quick search. The Analytics page breaks down status, courier, channel and daily orders. |

**Data.** `backend/scripts/generate_data.py` grows the 4 sample orders to exactly **1,000** and the 2 sample tickets to **163**. It uses a fixed seed, so the CSVs are byte-identical on every run (a test checks this).

The original rows are kept unchanged. Generated customers have realistic order counts (1–25 orders each), and order status depends on the order's age. The data deliberately includes edge cases: 58 delayed shipments, 7 shipped orders missing tracking, 19 customers with several open tickets, and tickets from numbers with no orders.

**Import.** This happens in `app/db/init_db.py`.
- The whole file loads in **one transaction**, so a bad row rolls back everything.
- It is **idempotent**: `INSERT … ON CONFLICT DO NOTHING` on the unique `order_id` / `ticket_id`, so re-running never duplicates.
- Phone numbers are normalised on the way in.

| Ticket view | Order search (mobile) |
|---|---|
| ![Tickets](docs/screenshots/tickets-desktop.png) | ![Orders on mobile](docs/screenshots/orders-mobile.png) |

---

## Would search still be fast with 1 lakh orders?

Yes. Every search path uses a **B-tree index** in SQLite, so lookups are O(log n): about 17 comparisons for 1 lakh rows instead of scanning all of them.

- **Order ID** uses a unique index on `orders.order_id`.
- **AWB** uses an index on `orders.awb`.
- **Phone** uses a **composite index on `(customer_phone, created_at)`**. SQLite finds the customer's rows and reads them already sorted by date, so "newest first" costs no extra sort step.
- **Delayed shipments** use `(status, created_at)`. That turns "shipped and older than the cutoff" into a single index range scan.
- **Open tickets per customer** use `(customer_phone, status)`, a covering index, so the count never touches the table rows.

`python scripts/explain_queries.py` prints the real plans, for example:

```
customer history (newest first):
    SEARCH orders USING INDEX ix_orders_phone_created (customer_phone=?)
delayed shipments:
    SEARCH orders USING INDEX ix_orders_status_created (status=? AND created_at<?)
open tickets for one customer:
    SEARCH tickets USING COVERING INDEX ix_tickets_phone_status (customer_phone=? AND status=?)
```

A test (`test_hot_queries_use_indexes_not_table_scans`) fails if any of these falls back to a full table scan. The ticket and delayed-shipment lists are paginated, and a search only returns one customer's orders, so no response grows with the table.

At much larger scale, or with many concurrent agents, I would move to Postgres with the same indexes. I'd also add a trigram index if agents need partial or fuzzy phone matches. SQLite handles 1 lakh rows comfortably.

---

## Bonus: launching in Dubai

I would make **country a dimension of the data and config, not a fork of the code**.

1. A `config/markets/{in,ae}.json` file per market would hold the currency (INR/AED), price list, delivery promise (for example "2–4 days in Dubai"), courier list, COD rules, phone format and supported languages.
2. KB entries would get `market` and `lang` fields. Shared facts (brewing, caffeine) stay in one entry. Market-specific facts (delivery times, prices, returns) become per-market entries, and the retriever filters by the customer's market before BM25 runs, so a Dubai customer never sees Indian delivery times.
3. The system prompt would take `{market}` and `{language}`, and the model would answer in the customer's language (English or Arabic). Arabic needs its own tokenizer stopwords and normalisation, or a switch to multilingual embeddings for that market.
4. Orders would carry `market` and `currency`. The phone normaliser would handle +971, and the reply templates would become per-market, per-language string tables.
5. The UI would use `Intl.NumberFormat` and support RTL for Arabic.
6. `eval/` would gain a per-market question set, so cost and quality are measured per country.

---

## API

All endpoints are under `/api`. Errors use one shape: `{"error": {"code", "message", "details"}}`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness check plus row counts |
| GET | `/dashboard/stats` · `/dashboard/analytics` · `/settings` | Dashboard figures, analytics and read-only config |
| GET | `/orders/search?q=&type=auto\|phone\|order_id\|awb` | Search, returning the customer and full history |
| GET | `/orders/{order_id}` · `/orders/{order_id}/history` | One order, or the customer's history |
| GET | `/orders/flags/delayed?page=` | Delayed shipments |
| GET | `/tickets?status=open\|closed\|all&page=` | Ticket list |
| GET | `/tickets/{id}` · `/tickets/{id}/suggested-reply` | Ticket with latest order, or the suggested reply |
| GET | `/tickets/flags/multiple-open` | Customers with more than 1 open ticket |
| POST | `/brew-buddy/chat` | `{"message": "..."}` returns the answer, route, sources, tokens and cost |
| GET | `/brew-buddy/health` | Provider, model, whether a key is set, and KB size |
| GET | `/evaluation/results` | Latest `comparison.json` |
| POST | `/evaluation/run` | **Dev only**: 403 unless `ENABLE_EVAL_API=true` and not production |

---

## Tests

All counts below come from the final run on this machine.

| Suite | Command | Result |
|---|---|---|
| Backend + AI (pytest) | `cd backend && pytest` | **214 passed** |
| Backend lint and types | `ruff check . && ruff format --check . && mypy app baseline.py scripts` | clean |
| Frontend unit (Vitest + React Testing Library) | `cd frontend && npm test` | **29 passed** |
| Frontend lint, types, build | `npm run lint && npm run typecheck && npm run build` | clean |
| End-to-end (Playwright, real backend + browser) | `cd frontend && npm run test:e2e` | **35 passed** |

**What they cover:**

- **Backend tests:**
  - CSV import: idempotent, transactional, originals preserved.
  - The generator is deterministic.
  - Search by every input type, including normalisation and invalid input.
  - Every reply template.
  - Delay-rule boundaries at exactly 7 days vs 7 days plus 1 minute, and a check that the SQL and Python versions of the rule agree.
  - Multi-open tickets, every API endpoint and the error shape.
  - Index usage.
- **AI tests:**
  - KB loading and BM25 ranking.
  - Hinglish retrieval, plus off-topic questions staying below the threshold.
  - Intent edge cases (for example "delivery" must not match the medical keyword "liver").
  - Routes: no LLM call for order or off-topic questions.
  - The cache, the provider adapters with mocked HTTP (usage parsing, missing usage, retry, timeout, key never logged), pricing, the baseline, and the evaluation harness.
- **Frontend unit tests:** dashboard states (loading, error, retry), navigation to every page, the mobile drawer and Escape key, search by phone, order ID and AWB, empty and validation states, the ticket list, reply editing, copy and reset, clipboard failure, and chat send, render, error and retry.
- **E2E tests:**
  - **Workflow 1:** search a phone number and get newest-first history; AWB highlight; empty state.
  - **Workflow 2:** open ticket T501, check the suggested reply mentions "packed" and DB10233, then edit, copy and reset it.
  - **Workflow 3:** ask Brew Buddy, check kb-002 is cited, and confirm order questions are handed over.
  - **Workflow 4:** follow a delayed shipment from the Dashboard to its flagged order.
  - Every page at 375 / 768 / 1024 / 1440 px with **no horizontal overflow**, mobile navigation, and the keyboard skip link.

E2E uses your installed Google Chrome by default. For Playwright's bundled browser, run `npx playwright install chromium` and set `E2E_BROWSER_CHANNEL=chromium`. The E2E backend uses a throwaway SQLite file in your temp directory and the mock provider, so it never touches your data or spends money. `SCREENSHOTS=1 npm run test:e2e` regenerates `docs/screenshots/`.

---

## Project structure

```
daily-brew-support/
├── AGENTS.md                 # context and rules given to the AI coding agent
├── AI_NOTES.md               # where the AI went wrong, and a decision I made myself
├── ai-logs/                  # exported AI session logs (see ai-logs/README.md)
├── kb/                       # 23 knowledge-base entries (kb-001…005 are the originals)
├── eval/                     # questions.txt (15), expected.md, evaluation.py CLI
├── results/                  # results_baseline.json, results_optimized.json, comparison.json
├── config/model_pricing.json # per-model prices and USD→INR rate
├── data/                     # orders.csv (1,000 rows), tickets.csv (163 rows)
├── docs/screenshots/         # generated by Playwright
├── backend/
│   ├── baseline.py           # the starter code, kept
│   ├── app/
│   │   ├── api/routes/       # health, dashboard, orders, tickets, brew_buddy, evaluation
│   │   ├── core/             # settings, JSON logging, error handling
│   │   ├── db/ models/       # SQLAlchemy engine, schema, CSV import
│   │   ├── repositories/     # all SQL lives here
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── services/orders/  # search parsing, flags
│   │   ├── services/tickets/ # reply templates
│   │   └── services/ai/      # BM25, retriever, intents, prompts, providers, cache, pricing, evaluation
│   ├── scripts/              # generate_data.py, init_db.py, explain_queries.py
│   └── tests/                # pytest (tests/ai/ for Brew Buddy)
└── frontend/
    ├── src/pages/            # Dashboard, Orders, Tickets, Brew Buddy, Analytics, Settings
    ├── src/components/       # UI kit, badges, OrderCard, ReplyEditor
    ├── src/hooks/ services/  # TanStack Query hooks, typed API client
    └── e2e/                  # Playwright workflows and responsive checks
```

---

## Assumptions

- **"Now" for the delayed flag.** The sample data is a snapshot around 26–27 Nov 2026, so `.env.example` pins `AS_OF_DATE=2026-11-27T18:00:00`. Without the pin, every shipped order would be "delayed" when you run this later. Delete the line to use the real clock. The clock is injected, so tests control it exactly.
- **Ship date.** The CSV has no shipped-at column, so `created_at` stands in for it: "shipped more than 7 days ago" becomes "ordered more than 7 days ago and still shipped". Since orders ship in 1–2 days (`kb-004`), this flags slightly early. With a real `shipped_at`, I would use it.
- **"More than 7 days"** is strict: exactly 7 days old is not delayed, and 7 days plus 1 minute is. This is tested.
- **The suggested reply uses the customer's latest order**, as the brief says, even if the ticket might be about an older one. The full history is one click away.
- **Phone numbers** are Indian mobiles, stored as 10 digits.
- **The same model is used for baseline and optimised**, so the comparison isolates what the prompt and routing changes do. The brief's "always uses a big model" point is addressed by defaulting to a small model (`flash-lite`) for both.
- All names, phone numbers and orders are fictional.

## Known limitations

- **The live benchmark has not been run** and good answers are ungraded (see above).
- BM25 sometimes pulls a weakly related third entry (for example caffeine for the leaking-bottle question). It does no harm, because the prompt tells the model to use only relevant facts, but it costs a few tokens.
- Intent detection is regex-based. It is easy to reason about but will miss phrasings it has never seen. Off-topic questions that share words with the KB (for example "coffee prices in Brazil") will reach the LLM, where the system prompt keeps the answer to KB facts.
- The cache is in-process memory, so it resets on restart and isn't shared between workers.
- There is no authentication on the support tool: it is meant for local use only.

## What I'd do with another week

1. Run the live benchmark on two models (`gemini-2.5-flash-lite`, `gpt-4o-mini`), grade by hand, then add an LLM-as-judge pass and compare it with my grades.
2. Add model routing: a small model by default, escalating to a bigger one only when retrieval confidence is low or the question is multi-part.
3. Use hybrid retrieval, adding small embeddings next to BM25 for paraphrases and Hinglish.
4. Track feedback and resolution in the tool: mark a ticket replied or closed, and record which suggested replies agents edited heavily (a signal to improve the templates).
5. Add a `shipped_at` column and courier tracking webhooks, so the delayed flag uses real ship dates.
6. Add auth (Google SSO for the team), Postgres and a Docker Compose setup.

## Security and privacy

- API keys are read only from `backend/.env`, which is git-ignored and held in `SecretStr`. Keys are sent in request headers, never in URLs, and never logged. The frontend never sees a key.
- Logs record the path only, without the query string (which can contain phone numbers), and store a hash of chat questions instead of their text.
- Inputs are validated with Pydantic (length and character set), and customer chat text is delimited inside the prompt.
- The paid evaluation endpoint is disabled by default and refuses to run in production.

## How I worked with AI

I used an AI coding agent throughout. `AGENTS.md` holds the project context and rules I gave it. `AI_NOTES.md` lists the places it got things wrong and how I caught each one, plus a decision I made against its suggestion. Session logs are in `ai-logs/`.
