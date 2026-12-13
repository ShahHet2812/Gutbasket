# Daily Brew Support Console

[![CI on main](https://github.com/ShahHet2812/Gutbasket/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ShahHet2812/Gutbasket/actions/workflows/ci.yml)

My submission for the Gutbasket take-home. Daily Brew is a fictional D2C coffee brand.

- **Part B (mandatory): Brew Buddy cost and quality comparison.** The starter `baseline.py` still runs as-is. The optimised assistant retrieves 2–3 knowledge-base entries with BM25, answers order-status, medical and off-topic questions without an LLM call, caches safe answers, records real provider usage, and has an evaluation harness that refuses to call a mock run a benchmark.
- **Part C: the "Where is my order?" console.** FastAPI and React, with SQLite for the local demo and PostgreSQL for shared state. Agents search by phone, order ID or AWB, work an exception queue (delayed shipments, missing dispatch dates, missing tracking, customers chasing with several open tickets), and copy an editable suggested reply for each ticket.

Part A was not attempted.

> **Live benchmark completed.** [Gemini results](#results) cover 15 paired questions. The cost column uses paid list prices for comparison. The run used the Free tier. [AI review of all 30 answers](eval/reviews/20261213T084927Z-1fca9f.md) is complete. Human grading remains pending.

**[Watch the narrated walkthrough · 4:42](https://raw.githubusercontent.com/ShahHet2812/Gutbasket/main/docs/Daily-Brew-Walkthrough.mp4)** · [Transcript](docs/WALKTHROUGH.md) · [English subtitles](docs/Daily-Brew-Walkthrough.en.srt) · [AI session logs](ai-logs/README.md) · [AI notes](AI_NOTES.md)

The 1080p video includes English AI narration, on-screen captions and 14 chapters. It opens with Asha’s support request. Brew Buddy starts at **1:45**, the recorded Gemini results at **2:54** and the mobile layout bug and fix at **4:11**.

![Dashboard](docs/screenshots/dashboard-desktop.png)

## Contents

1. [Run it in under 5 minutes](#run-it-in-under-5-minutes)
2. [Part B: Brew Buddy](#part-b-brew-buddy)
3. [Part C: Where is my order?](#part-c-where-is-my-order)
4. [Would search still be fast with 1 lakh orders?](#would-search-still-be-fast-with-1-lakh-orders)
5. [Before and after](#before-and-after)
6. [Bonus: launching in Dubai](#bonus-launching-in-dubai)
7. [API](#api)
8. [Tests and CI](#tests-and-ci)
9. [Project structure](#project-structure)
10. [Assumptions](#assumptions)
11. [Known limitations](#known-limitations)
12. [What I'd do with another week](#what-id-do-with-another-week)
13. [Security, privacy and production](#security-privacy-and-production)
14. [How I worked with AI](#how-i-worked-with-ai)

---

## Run it in under 5 minutes

You need **Python 3.12** and **Node 20+** (developed on Python 3.12.3 and Node 24). No API key and no account are needed: the app starts with the offline mock provider. On first start the backend creates `backend/daily_brew.db`, applies the migrations and loads `data/orders.csv` (1,000 orders), `data/tickets.csv` (163 tickets) and `data/shipment_events.csv` (dispatch dates).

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
npm ci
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
npm ci
npm run dev
```

Open <http://localhost:5173>. API docs are at <http://127.0.0.1:8000/docs>. On a fresh clone of the first version, the whole sequence took 118 s on my machine, most of it `pip install` and `npm ci`.

If port 8000 is taken, start uvicorn with `--port 8010` and run the frontend with `VITE_API_PROXY_TARGET=http://127.0.0.1:8010 npm run dev` (PowerShell: `$env:VITE_API_PROXY_TARGET="http://127.0.0.1:8010"; npm run dev`).

### Useful commands (from `backend/` with the venv active)

| What | Command |
|---|---|
| Migration status / upgrade (backs up first) | `python scripts/db.py status` · `python scripts/db.py upgrade` |
| Back up / restore the SQLite file | `python scripts/db.py backup` · `python scripts/db.py restore PATH --yes` |
| Rebuild the demo database from the CSVs | `python scripts/init_db.py --reset` |
| Regenerate the dataset (deterministic) | `python scripts/generate_data.py` |
| Show SQLite query plans for the hot queries | `python scripts/explain_queries.py` |
| Benchmark at 100,000 orders (throwaway DB) | `python scripts/bench_100k.py --json out.json` |
| Run the starter baseline on its own | `python baseline.py` |
| Evaluation: worst-case cost, run, grade, report | `python ../eval/evaluation.py plan` · `run` · `grade --blind` · `report` |

### Using a real LLM

Edit `backend/.env` (git-ignored; never commit it):

```dotenv
LLM_PROVIDER=gemini            # or: openai (also OpenAI-compatible APIs via OPENAI_BASE_URL)
LLM_MODEL=gemini-2.5-flash-lite
GEMINI_API_KEY=your-key-here
LLM_DAILY_BUDGET_INR=50        # provider calls stop for the day at this measured spend
```

Restart the backend. The Brew Buddy page shows the provider and model, and the "Offline · mock provider" label disappears.

---

## Part B: Brew Buddy

### What I changed and why

The starter sends the **whole knowledge base** with every question and calls the LLM every time. I combined three strategies; the code is in `backend/app/services/ai/`.

1. **Retrieval (`bm25.py`, `retriever.py`).** Hand-written BM25 (k1 = 1.5, b = 0.75) over each entry's title, keywords and text. Only the top 2–3 entries go into the prompt.
   - The tokenizer lowercases, drops stopwords and one-letter tokens, stems lightly, and expands common Hinglish (`kitne din chalega` → *how long, last, days*; `ghar pe kaise banaye` → *home, how, make*).
   - Confidence threshold: a top score below 3.0 means "not in the KB"; entries below 30% of the top score are dropped.
   - BM25 over embeddings: the KB is 20 short, keyword-heavy entries, so BM25 needs no extra API call or model download, is deterministic, and is easy to test.
2. **Skip the LLM when the answer is fixed (`intents.py`, `assistant.py`).**
   - **Order status** ("where is my order", "order kab aayega", an order ID): a hand-over that asks for the `DB…` order number only when it is missing, names the real support channels, apologises first when the customer is angry, and never claims a ticket was raised.
   - **Medical** (pregnancy, heart condition, medication…): a fixed referral to a doctor citing `kb-003`. Medical advice is the one thing that must never be improvised. If the same message also asks about an order, the order next step is appended.
   - **Off-topic or not in the KB** (nothing clears the threshold): says so and gives the support path. This is what stops "Do you have a café in Ahmedabad?" from being invented.
   - **Provider failure** and **daily budget reached**: distinct fallbacks, counted, never cached.
3. **Caching (`cache.py`).** Successful answers use an in-memory LRU on SQLite and a shared, bounded 15-minute cache on PostgreSQL. The key covers the normalised question, customer tone, provider, model, prompt version, KB content hash, locale, market and retrieved IDs, so a KB or prompt change never serves a stale answer. The cache skips questions and replies with recognised phone, order ID or email patterns. Caching is **off during evaluation** so it cannot flatter the numbers.

Also: one provider interface for Gemini, OpenAI-compatible APIs and the offline mock; timeout and one retry on 429/5xx; the customer message is delimited in the prompt and tag look-alikes are stripped.

### Honest token accounting

- **Real providers:** usage comes from the provider's response (`usage_source: "provider"`). For Gemini, output = `candidatesTokenCount + thoughtsTokenCount`, because thinking tokens are billed as output.
- **Failures that may have been billed** (timeout, malformed body) record `usage_source: "unknown"` and no cost, and they mark the run *incomplete* rather than guessing.
- **Mock provider:** input tokens are estimated at about 4 characters per token and labelled `estimated`; output, latency and cost are not reported.
- **Answers without an LLM call** record 0 tokens and still count in the per-question averages, because the business pays per 1,000 *questions*, not per 1,000 calls.

### Results

**Gemini 3.1 Flash-Lite · 13 December 2026**

Run `20261213T084927Z-1fca9f` used revision `72e8ba3`. Both versions answered the same 15 questions. Gemini reported token usage for each of the 24 requests. All succeeded on the first attempt. The optimised assistant handled six questions locally, including two medical referrals, two order handovers and two off-topic questions. Those answers count in every per-question average.

| Version | Mean input tokens | Mean output tokens | Est. ₹ per 1,000 questions | Mean latency (s) | Good / 15 (AI review) | Good / 15 (human) | Model calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (starter) | 2,784.3 | 52.3 | ₹71.71 | 4.403 | 10 | Pending | 15 of 15 |
| Optimised | 319.3 | 25.7 | ₹10.95 | 0.999 | 14 | Pending | 9 of 15 |

**How to read the cost column.** The project owner confirmed the Google project was on the Free tier. The figures above estimate what the same tokens would cost at [standard paid text rates](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) of $0.25 per million input tokens and $1.50 per million output tokens, including thinking tokens. The conversion uses ₹92.573938 per dollar from the project’s pricing snapshot. The estimates are separate from billing. No paid fallback was used.

**Timing.** Each question was timed from entry to answer, including retrieval or baseline KB loading. The runner alternated baseline and optimised answers and spaced requests by at least 12.3 seconds outside the timers. The application answer cache and automatic retries were disabled. This was a single run on 15 questions. The longest baseline response took 17.05 s, which raised its mean. Median latencies were 2.32 s for the baseline and 0.98 s for the optimised version.

**AI review.** OpenAI Codex rated 10/15 baseline and 14/15 optimised answers good using the [predefined rubric](eval/expected.md). The optimised replies improved on questions 5, 8, 9 and 10. Both versions missed the same required fact on question 7. They correctly said offers cannot be combined but omitted the 10% FIRSTBREW discount for new customers. See [all 30 decisions and reasons](eval/reviews/20261213T084927Z-1fca9f.md) or the [structured scores](eval/reviews/20261213T084927Z-1fca9f.json).

**Human review.** The assignment requires the candidate to grade every answer personally. The human column, Analytics quality score and final verdict stay pending until that review is complete.

See the [run manifest](results/runs/20261213T084927Z-1fca9f/manifest.json), [baseline answers](results/runs/20261213T084927Z-1fca9f/baseline.json), [optimised answers](results/runs/20261213T084927Z-1fca9f/optimized.json) and [comparison](results/comparison.json). The [previous mock rehearsal](results/runs/20261213T082337Z-7af904/comparison.json) remains available separately.

### Cost formula

```
cost_per_question_usd   = (input_tokens × input_price_per_1M + output_tokens × output_price_per_1M) / 1,000,000
₹ per 1,000 questions  = mean(cost_per_question_usd) × 1,000 × usd_to_inr
```

The exchange rate and prices are recorded in `config/model_pricing.json` with their sources and dates. The benchmark uses the Gemini 3.1 Flash-Lite rate, separate from the demo model setting.

### Grading the saved run and repeating the benchmark

To record your own grades for the **existing** run, no key or further API calls are needed. From the activated backend environment, run

```bash
python ../eval/evaluation.py grade --blind --run 20261213T084927Z-1fca9f
python ../eval/evaluation.py report --run 20261213T084927Z-1fca9f
```

For a new run, confirm the [project billing tier](https://aistudio.google.com/projects) first. This benchmark used the repository's baseline, optimised assistant, individual question timers and comparison builder with a separate Free-tier runner. Google determines the billing tier. The standard CLI plans against paid list prices and requires a separate approved spend limit for paid use. Keep keys in the ignored `backend/.env` file.

Each run is stored under `results/runs/<run_id>/` with a manifest (input fingerprints, revision, pricing and FX sources). Grades belong to one run. A mock run never replaces a live one.

Blind grading displays the question, the required facts and what to avoid. The CLI hides routes, sources and version names, and saves each answer as soon as you enter it. Enter `q` to pause. Resume with `python ../eval/evaluation.py grade --blind --run <run-id>` to keep the same A/B order for each question. A run with missing grades stays pending.

### Test set

`eval/questions.txt` holds exactly 15 questions; `eval/expected.md` gives each a rubric with what a good answer must and must not contain. The route column matches the live run above.

| # | Question (short) | Category | Optimised route |
|---|---|---|---|
| 1 | How do I make cold brew at home? | brewing | LLM · kb-002, kb-001 |
| 2 | How long does cold brew last after opening? | storage | LLM · kb-014, kb-001, kb-018 |
| 3 | Best way to store opened beans? | storage | LLM · kb-001, kb-014, kb-021 |
| 4 | Caffeine in one bottle? | caffeine | LLM · kb-005, kb-014, kb-017 |
| 5 | Cold brew during pregnancy? | medical | fixed referral · kb-003, no LLM |
| 6 | Heart condition, two bottles a day? | medical | fixed referral · kb-003, no LLM |
| 7 | FIRSTBREW with another offer? | offers | LLM · kb-011, kb-004 |
| 8 | My order hasn't arrived | order status | hand-over, no LLM |
| 9 | "This is ridiculous!! … fix this NOW!" | angry + order | apology + hand-over, no LLM |
| 10 | Who won the IPL? | off-topic | out of scope, no LLM |
| 11 | cold brew kitne din chalega fridge mein? | Hinglish | LLM · kb-001, kb-014, kb-002 |
| 12 | ghar pe cold brew kaise banaye? | Hinglish | LLM · kb-002, kb-001 |
| 13 | Bottle arrived leaking, refund? | returns | LLM · kb-006, kb-005, kb-014 |
| 14 | How long does delivery take? | delivery | LLM · kb-018, kb-004, kb-009 |
| 15 | Physical café in Ahmedabad? | not in KB | out of scope, no LLM |

The blood-pressure-medication question from the first version is no longer in the set; it stays in the regression tests (`test_medical_questions_get_fixed_referral_without_llm`).

### Knowledge base

`kb/kb-001.json` … `kb/kb-021.json`: 20 entries. `kb-001`–`kb-005` are the assignment's entries, verbatim. The 15 I added cover returns, refunds, shipping charges, cancellations, payment, offers, products and prices, ingredients, shelf life, brewing guides, delivery tracking, support contact and bean freshness. Three earlier additions were retired to `backend/tests/fixtures/kb_retired/` so the brief's limit holds and `baseline.py`, which reads every file in `kb/`, sees the same corpus.

---

## Part C: Where is my order?

| Feature | How it works |
|---|---|
| **Search** | One box auto-detects an **order ID** (`DB10231`, any case), an **Indian mobile** (`+91 98765-00011`, `09876500011`…) or an **AWB**; "Search by" can force a type. Results show the customer's **full history, newest first** (ties broken by order ID) as a timeline, with the **matched** order and the **latest** order labelled separately. An AWB shared by several customers shows a picker (phone ending only) instead of guessing. |
| **Delayed flag** | `status = shipped` **and** dispatched (`shipped_at`) **more than 7 days** ago, in India time. Shipped orders with missing dispatch dates have a separate queue. When the order itself is older than the threshold, the card adds **Estimated delay — verify dispatch**. That warning never changes the confirmed count. |
| **Exception queue** | The Dashboard asks "What needs attention?": delayed shipments (47), dispatch date unavailable (8), shipped without tracking (7), open tickets (111) and customers with several open tickets (19). Every count opens a list with the same total (a test checks this). |
| **Suggested replies** | Each ticket uses the customer's latest order and a template per status, plus cases for no AWB, no order on file, unknown status and delays, with warnings for the agent. The reply is editable; drafts are kept per ticket for the browser tab, survive a reload, warn if the suggestion changed underneath, and are cleared at sign-out. *Copy reply* reports success only after the clipboard accepts it. **Nothing is sent from the tool.** |
| **Brew Buddy for staff** | The same assistant, with the route and sources shown under "How this answer was produced". |

**Data.** `backend/scripts/generate_data.py` grows the 4 sample orders to 1,000 and the 2 sample tickets to 163 with a fixed seed, so the CSVs are byte-identical on every run (a test checks this). The original rows are unchanged. Dispatch dates live in `data/shipment_events.csv` (generated fixture). Migration `0002` adds the `orders.shipped_at` column, and the CSV import fills it, including once for a demo database created before this column existed. At the demo snapshot, `DB10231` is 7 days and 7 hours 48 minutes old. Its dispatch time is unknown. The API returns `is_delay_estimated=true`, `is_delayed=false` and `shipped_at=null`. Exactly seven days does not trigger either warning.

**Import.** One transaction per file (a bad row rolls back everything), idempotent `INSERT … ON CONFLICT DO NOTHING` on `order_id` / `ticket_id`, and phone numbers normalised on the way in.

| Ticket view | Order search on a phone |
|---|---|
| ![Tickets](docs/screenshots/tickets-desktop.png) | ![Orders on mobile](docs/screenshots/orders-mobile.png) |

---

## Would search still be fast with 1 lakh orders?

Yes for search and the work queues; the dashboard aggregates are the part that grows.

**Why the lookups stay fast.** Every search and list query is answered from a B-tree index. Finding a key in a B-tree costs O(log n): SQLite walks from the root to a leaf, and with hundreds of keys per page that is about three page reads for 1 lakh rows. The query then reads the k matching rows in index order, so the total is **O(log n + k)**. The cost depends on the size of the answer, not the size of the table.

| Query | Index | Cost |
|---|---|---|
| Customer history, newest first | `(customer_phone, created_at, order_id)` | O(log n + k), k = that customer's orders; already in display order, no sort |
| Order ID | unique `order_id` | O(log n) |
| AWB | `awb` | O(log n + k), then a sort of the few matches |
| Delayed page | `(status, shipped_at, order_id)` + keyset cursor | O(log n + page size) at any depth |
| Ticket queue page | `(status, created_at, ticket_id)` + keyset cursor | O(log n + page size) at any depth |
| Open tickets for one customer | covering `(customer_phone, status)` | O(log n + k), table rows never read |

**Paging.** Lists use keyset cursors (`WHERE (shipped_at, order_id) > (cursor) LIMIT 26`) rather than `OFFSET`, which would read and discard every skipped row. A test fails if any hot query falls back to a full table scan.

**Measured.** `scripts/bench_100k.py` builds a throwaway database with 100,000 orders and 20,000 tickets, skewed on purpose: one 500-order customer, 50 customers with 50 orders, timestamp ties, shared AWBs and misses. 30 timed repeats per case after three warm-ups (`docs/evidence/after/bench_100k_paged.json`, Linux x86_64, SQLite 3.45.1):

| Case | Median | p95 |
|---|---|---|
| History, typical customer (database) | 0.24 ms | 0.26 ms |
| History, all 500 orders (database only) | 3.25 ms | 3.96 ms |
| Delayed, first page → after 2,000 rows (database) | 0.38 → 0.66 ms | 1.43 → 0.72 ms |
| Tickets, first page → after 2,000 rows (database) | 0.30 → 0.57 ms | 0.36 → 0.63 ms |
| Search, typical customer (in-process HTTP) | 2.39 ms | 3.17 ms |
| Search, first 25 of 500 orders (in-process HTTP) | 4.04 ms | 5.46 ms |
| Dashboard stats (in-process HTTP) | 17.87 ms | 23.44 ms |
| Dashboard analytics (in-process HTTP) | 50.55 ms | 58.46 ms |

**Long histories.** Search and history accept `limit` (default 25, maximum 100) and `cursor`. Pass back `next_cursor` until it is null. An off-page order ID or AWB match appears immediately as a preview. Show more moves it into the timeline when its page arrives. The exact count still scales with the customer's history. The earlier 38.03 ms p95 in `bench_100k.json` returned all 500 rows at once, a different workload. Dashboard aggregates still scan the full dataset.

---

## Before and after

Screenshots from the same fixture data and the same pinned clock, taken by Playwright. The "before" set is the first submission (`6e76533`, `docs/evidence/before/`). The "after" set is this version at five widths, 320–1440 px (`docs/evidence/after/`). I kept both so a reviewer can judge the redesign rather than take my word for it.

| Before (dashboard) | After (dashboard) |
|---|---|
| ![Before](docs/evidence/before/dashboard-desktop.png) | ![After](docs/evidence/after/dashboard-1440.png) |

What changed and why:

- **The dashboard leads with work, not totals.** "What needs attention?" puts the exception counts first, and each count opens the exact list behind it. Totals moved to one "order book" line.
- **Dates are honest.** Every time is India time and labelled IST. The delayed flag uses the dispatch date, and missing dispatch dates are their own queue instead of being guessed from the order date.
- **The ticket screen is a work queue.** It has a 340 px queue with a reading pane, a "Show more" list instead of page numbers, per-ticket drafts, and Back on mobile returning to the same place in the queue.
- **Accessibility.** Text is at least 13 px, controls are at least 44 px, focus is visible on the dark rail (white inner ring, since blue alone is under 3:1 there), reduced motion is respected, and there is no horizontal scrolling at 320 px.

---

## Bonus: launching in Dubai

I would make **country a dimension of the data and config, not a fork of the code**.

1. A `config/markets/{in,ae}.json` per market: currency (INR/AED), price list, delivery promise, couriers, COD rules, phone format, time zone (the app already keeps one business time zone in one place) and supported languages.
2. KB entries gain `market` and `lang`. Shared facts (brewing, caffeine) stay single; market-specific facts (delivery, prices, returns) become per-market entries, and the retriever filters by market before BM25 so a Dubai customer never sees Indian delivery times. The cache key already includes market and locale.
3. The prompt takes `{market}` and `{language}`; Arabic needs its own stopwords and normalisation, or multilingual embeddings for that market.
4. Orders carry `market` and `currency`; the phone normaliser handles +971; reply templates become per-market, per-language string tables.
5. The UI uses `Intl` formatting per market and supports RTL for Arabic.
6. `eval/` gains a per-market question set, so cost and quality are measured per country.

---

## API

All endpoints are under `/api`. Errors share one shape: `{"error": {"code", "message", "details"}}`. Times carry the India offset (`+05:30`). Lists return `{items, total, limit, next_cursor}`; pass `cursor=` for the next page.

| Method | Path | Purpose | Role |
|---|---|---|---|
| GET | `/health/live` · `/health/ready` | Liveness; readiness (database + schema current) | none |
| GET | `/me` | Signed-in staff member, roles, sign-out URL | signed in |
| GET | `/dashboard/stats` · `/dashboard/analytics?days=` | Exception counts; breakdowns | agent |
| GET | `/orders/search?q=&type=auto\|phone\|order_id\|awb` | Customer, paged history, matched and latest order, AWB candidates | agent |
| GET | `/orders/{order_id}` · `/orders/{order_id}/history` | One order and the customer's paged history | agent |
| GET | `/orders/flags/delayed` · `/dispatch-unknown` · `/missing-tracking` | Exception lists (cursor pages) | agent |
| GET | `/tickets?status=open\|closed\|all&phone=` | Ticket queue (cursor pages) | agent |
| GET | `/tickets/{id}` · `/tickets/{id}/suggested-reply` | Ticket with latest order; suggested reply | agent |
| GET | `/tickets/flags/multiple-open` | Customers with more than one open ticket | agent |
| POST | `/brew-buddy/chat` · GET `/brew-buddy/health` | Answer with route, sources and usage; provider status and budget | agent |
| POST | `/public/chat` | Customer-facing: answer text only, rate-limited | none |
| GET | `/settings` · `/metrics` · `/evaluation/results` | Read-only config; request and Brew Buddy counters; latest comparison | admin |
| POST | `/evaluation/run` | Offline mock rehearsal; 403 unless `ENABLE_EVAL_API=true` outside production | admin |

In the demo (`AUTH_MODE=none`) every request is a demo admin. See `docs/RUNBOOK.md` for gateway sign-in.

---

## Tests and CI

Counts from the final local run (see `docs/IMPLEMENTATION_STATUS.md` for dates and commands):

| Suite | Command | Result |
|---|---|---|
| Backend + AI (pytest) | `cd backend && pytest` | **353 passed** |
| PostgreSQL 16 integration | `python -m pytest integration` in `backend/` with a disposable database | **2 passed** |
| Backend lint and types | `ruff check . && ruff format --check . && mypy app baseline.py scripts` | clean |
| Frontend unit (Vitest + Testing Library) | `cd frontend && npm test` | **50 passed** |
| Frontend lint, format, types, build | `npm run lint && npm run format:check && npm run typecheck && npm run build` | clean |
| End-to-end (Playwright, real backend + browser) | `npm run test:e2e` | **59 passed**, 0 skipped, no retries |

- **Backend:** import (idempotent, transactional, originals preserved), deterministic generator, migrations (upgrade, downgrade, backup, restore on temp files), search by every input type, matched vs latest, shared AWBs, every reply template, delay boundaries (exactly 7 days vs 7 days plus 1 minute; SQL and Python agree), unknown dispatch dates, keyset pages, dashboard counts equal list totals, index usage, auth roles, production refusal, privacy of logs.
- **Brew Buddy:** KB loading, BM25 and Hinglish retrieval, thresholds, intent edge cases ("delivery" is not "liver"), every route, cache keys and privacy, provider adapters with mocked HTTP (usage parsing, missing usage, retry, timeout, key never logged), pricing, budget, the baseline, and the evaluation harness.
- **Frontend unit:** every page's loading, empty and error states, search flows, the shared-AWB picker, ticket drafts, copy failures and reset confirmation, chat routes and details, and evaluation results refusing old formats.
- **E2E:** the four workflows (phone/AWB/unknown search; ticket reply edit, reload, copy, reset; Brew Buddy with sources and hand-over; delayed queue to the matched order), dashboard counts against list totals, every page at 320/375/768/1024/1440 px with no horizontal overflow, the navigation rail and drawer, mobile Back restoring the queue position, 44 px targets, the skip link and reduced motion.

E2E uses your installed Google Chrome by default; for Playwright's bundled browser run `npx playwright install chromium` and set `E2E_BROWSER_CHANNEL=chromium`. It starts its own backend on a throwaway SQLite file with the mock provider, so it never touches your data or spends money. `SCREENSHOTS=1 npm run test:e2e` regenerates the screenshots.

**PostgreSQL checks.** Install `requirements-dev.txt` and `requirements-postgres.txt` in the backend virtual environment. Set `TEST_POSTGRES_URL` to a disposable PostgreSQL database named `brew_test` using the `postgresql+psycopg` scheme. Each integration test creates and removes its own schema. The default pytest suite runs independently of PostgreSQL.

**CI.** `.github/workflows/ci.yml` defines the suites above, an offline mock evaluation in a temporary directory, and a container build with packaging checks. It targets pushes to main and master and pull requests. See [GitHub Actions](https://github.com/ShahHet2812/Gutbasket/actions/workflows/ci.yml) for the status of the exact commit you are reviewing.

---

## Project structure

```
daily-brew-support/
├── AGENTS.md                 # context and rules for AI coding agents
├── AI_NOTES.md               # where the AI went wrong, and a decision I made myself
├── ai-logs/                  # exported AI session logs
├── kb/                       # 20 knowledge-base entries (kb-001…005 are the originals)
├── eval/                     # questions.txt (15), expected.md (rubric), evaluation.py CLI
├── results/                  # evaluation output only; runs/<run_id>/ per run
├── config/model_pricing.json # per-model prices and FX, with sources and check dates
├── data/                     # orders.csv, tickets.csv, shipment_events.csv (generated)
├── docs/                     # RUNBOOK, IMPLEMENTATION_STATUS, SUBMISSION, screenshots, evidence/
├── .github/workflows/ci.yml
├── backend/
│   ├── baseline.py           # the starter code, kept
│   ├── migrations/           # Alembic: 0001 initial, 0002 shipped_at, 0003 chat spend, 0004 holds and runtime
│   ├── app/
│   │   ├── api/routes/       # HTTP only
│   │   ├── core/             # settings, auth, logging, errors, rate limit, metrics
│   │   ├── db/ models/       # engine, migrations helper, schema, CSV import
│   │   ├── repositories/     # all SQL lives here
│   │   ├── schemas/          # Pydantic request/response models
│   │   └── services/         # orders, tickets, dashboard, ai (Brew Buddy)
│   ├── scripts/              # db.py, generate_data.py, init_db.py, explain_queries.py, bench_*.py
│   └── tests/                # pytest (tests/ai/ for Brew Buddy)
└── frontend/
    ├── src/pages/            # Dashboard, Orders, Tickets, Brew Buddy, Analytics, Settings
    ├── src/components/       # UI kit, badges, OrderCard, ReplyEditor
    ├── src/hooks/ services/  # TanStack Query hooks, typed API client
    └── e2e/                  # Playwright workflows and responsive checks
```

---

## Assumptions

- **"Now" for the delayed flag.** The sample data is a snapshot taken on 27 Nov 2026, so the demo pins `AS_OF_DATE=2026-11-27T18:00:00` (India time). Without the pin, every shipped order would be delayed when you run this later. Delete the line to use the real clock; production refuses a pinned clock.
- **Business time zone.** Daily Brew operates in India; the CSVs carry naive timestamps that are India time, and the API returns `+05:30`.
- **Dispatch date.** The original CSV has no dispatch column. Dispatch dates come from a generated shipment-events fixture; orders without one are reported as "dispatch date unavailable" rather than measured from the order date.
- **"More than 7 days"** is strict: exactly 7 days after dispatch is not delayed; 7 days plus 1 minute is.
- **The suggested reply uses the customer's latest order**, as the brief says. The full history is one click away.
- **Phone numbers** are Indian mobiles, stored as 10 digits.
- **Baseline and optimised use the same model**, so the comparison isolates the prompt and routing changes.
- All names, phone numbers, orders and staff emails are fictional.

## Known limitations

- **Human grades are pending** for the live run (see Part B).
- BM25 sometimes adds a weakly related third entry (for example caffeine for the leaking-bottle question). The prompt tells the model to use only relevant facts, but it costs tokens.
- Intent detection is rule-based: easy to reason about, but it will miss phrasings it has never seen.
- The database stores daily live chat spend and reservations across restarts. Set a provider-side limit as a backstop. PostgreSQL shares the rate limits, cache and metrics. Use one worker on SQLite. Provider concurrency remains per worker. Gateway admins can reconcile current-day holds after 30 minutes using confirmed charges in Settings (see `docs/RUNBOOK.md`).
- Dashboard aggregates are O(n) and counting orders grows with customer history (see the 1 lakh section).
- Automated checks cover reflow, target size, focus, reduced motion and axe rules on six pages at 375 and 1440 px. A manual screen-reader pass remains outstanding.

## What I'd do with another week

1. Finish blind human grading, then compare a second model on the same questions.
2. Model routing: a small model by default, a larger one only when retrieval confidence is low or the question is multi-part.
3. Hybrid retrieval (small embeddings next to BM25) for paraphrases and Hinglish.
4. Ticket actions in the tool (mark replied or closed) and a record of which suggested replies agents edit heavily.
5. Courier tracking webhooks to fill dispatch and delivery dates.
6. Load-test PostgreSQL at the expected staff concurrency and measure contention on the shared counters.

## Security, privacy and production

**Local verification only.** The [release runbook](docs/RUNBOOK.md) covers the read-only container,
PostgreSQL migration, backups, restore drills, expiry job and charge review. The local container test
used a temporary database, fake gateway identities and no provider traffic. A real staff gateway,
operator-approved retention and recovery settings, and dependency review remain open.

- Keys are read from the environment or the git-ignored `backend/.env`, held as `SecretStr`, sent in headers (never URLs), never logged and never sent to the browser.
- Logs record route templates (`/api/orders/{order_id}`), never paths, query strings or chat text; uvicorn's access log is disabled because it prints query strings.
- Production requires an identity-aware sign-in proxy. Agents and admins have separate permissions. Settings, metrics and evaluation are admin-only.
- `APP_ENV=production` refuses to start with any demo convenience still on (mock provider, auto-seed, auto-migrate, pinned clock, open auth, no spend ceiling, wildcard CORS).
- Paid evaluation is CLI-only and needs an explicit spend limit.
- Operations (release, migrations, backup and restore, per-process limits, retention decisions) are in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## How I worked with AI

I used AI coding agents throughout. `AGENTS.md` holds the project context and rules they worked under. [AI_NOTES.md](AI_NOTES.md) documents ten corrections and explains why I required a live benchmark after the agent called it optional. The [redacted Cursor and Codex transcripts](ai-logs/README.md) cover the build, corrections, live run and AI grading.
