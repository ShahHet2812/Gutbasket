# Submission guide

For the candidate (Shubham). Nothing here is submitted, pushed or sent on your behalf. Tick items yourself.

## 1. Submission checklist

**Must do before submitting**

- [ ] Write the "decision I made myself" section at the end of `AI_NOTES.md` in your own words, about something that really happened.
- [ ] Export the AI session logs into `ai-logs/` and redact them (checklist in `ai-logs/README.md`).
- [ ] Decide on the live benchmark:
  - **With a key:** set it in `backend/.env`, run `plan`, then `run --max-spend-inr <limit> --yes`, `grade --blind` and `report`. Paste the printed table into the README's Results section and commit `results/`.
  - **Without one:** submit as is. The README and Analytics page say plainly that only an offline mock rehearsal exists.
- [ ] Record the walkthrough video (script below, 4:45), upload it where the brief asks, and put the link where the brief asks.
- [ ] Read the README top to bottom once more; check the screenshots render on the hosting site.
- [ ] Push the branch and submit. (Not done by the agent.)

**Already verified locally** (commands and dates in `docs/IMPLEMENTATION_STATUS.md`)

- [x] Fresh-clone setup in under 5 minutes; no key or account needed.
- [x] Backend tests, lint, types; frontend lint, format, types, unit tests, build; Playwright end to end.
- [x] Mock evaluation in `results/` at a clean revision, clearly labelled as not a benchmark.
- [x] 100k-order benchmark and query plans in `docs/evidence/after/`.
- [x] No secrets, `.env`, databases, virtualenvs or `node_modules` tracked.

**Optional**

- [ ] Screen-reader pass (NVDA or VoiceOver) over the Dashboard, Tickets and Brew Buddy pages.
- [ ] Let CI run once on the hosting site after pushing (`.github/workflows/ci.yml`).

## 2. Recording script (4:45)

Before recording, prepare the following:

- Start the backend and frontend from a fresh `backend/daily_brew.db`, using the mock provider and the pinned clock from `.env.example`.
- Set the browser to 1440 px wide. Open the README in a second tab.
- Close other tabs and notifications.

| Time | Show | Say (in your own words) |
|---|---|---|
| 0:00–0:20 | README header | What Daily Brew is; I did Parts B and C; everything runs offline with no key. |
| 0:20–0:45 | Brew Buddy: ask "How do I make cold brew at home?" | Only 2–3 KB entries go into the prompt instead of the whole KB. Open "How this answer was produced" to show the route and sources. |
| 0:45–1:10 | Ask "Is it okay to drink cold brew during pregnancy?", then "My order hasn't arrived yet" | Medical questions get a fixed referral to a doctor and order questions get a hand-over. Neither calls the LLM, because neither should be improvised. |
| 1:10–1:40 | Analytics → evaluation table | Mock rehearsal: the prompt is about 85% smaller by estimate, and 6 of 15 questions need no call. Cost, latency and quality say "Unavailable" because no live run happened. I don't claim savings I haven't measured. |
| 1:40–2:10 | Dashboard | "What needs attention?": 47 delayed, 8 with no dispatch date, 7 missing tracking. Delayed means dispatched more than 7 days ago, in India time. I don't guess a dispatch date that doesn't exist. |
| 2:10–2:35 | Click the first delayed order in the exception queue | It opens the customer's history with the matched order labelled and the latest order labelled separately. |
| 2:35–2:55 | Orders: search `9876500011`, then `DL883201` | Phone and AWB search are auto-detected, with full history, newest first. |
| 2:55–3:30 | Tickets: open T501, edit the reply, reload, copy | Suggested reply from the latest order (packed, DB10233). The edit survives a reload, Copy confirms only when the clipboard accepted it, and there is no Send button: agents paste into the real channel. |
| 3:30–4:05 | README → "Would search still be fast with 1 lakh orders?" | B-tree indexes mean O(log n + k): the cost follows the answer size, not the table. Keyset pages: a page after 2,000 rows took 0.65 ms against 0.38 ms for the first. The dashboard aggregates are O(n), 47 ms at 1 lakh. |
| 4:05–4:30 | `docs/IMPLEMENTATION_STATUS.md` ledger, CI file | Test counts, the ledger states, and what is still open: the live benchmark, grades and a screen-reader pass. |
| 4:30–4:45 | — | With another week: a live benchmark on two models, model routing, courier webhooks for real dispatch dates. |

Keep each segment to its slot. If something fails on camera, say so and move on. Don't re-record to hide it.

## 3. Live-round guide

Where to make the likely live changes, and how to check each one. Run the named tests, then the full suites.

| Change | Where | Check |
|---|---|---|
| Delay threshold (for example 5 days) | `DELAYED_THRESHOLD_DAYS` in `backend/.env`; the rule itself is in `app/services/orders/flags.py` (Python) and `OrderRepository` (SQL) | `pytest tests/test_flags.py`; the dashboard count and the delayed list still match |
| A new order status (for example `out_for_delivery`) | Reply template in `app/services/tickets/`; badge in `frontend/src/components/badges.tsx`; types in `frontend/src/types/api.ts` | `pytest tests/test_suggested_replies.py`; `npm test` |
| A new column | New Alembic revision in `backend/migrations/versions/` (never edit `0001`/`0002`), model, schema, TS type | `pytest tests/test_migrations.py`; `python scripts/db.py upgrade` on a copy |
| A new KB entry | `kb/kb-0NN.json` (the id matches the file name). There are 20 now; the brief's limit is 15 additions | `pytest tests/ai/test_knowledge_base_retrieval.py`; rerun the mock evaluation |
| A new intent or route for Brew Buddy | `app/services/ai/intents.py`, `assistant.py`; route label in `frontend/src/pages/BrewBuddyPage.tsx` | `pytest tests/ai/test_intents.py tests/ai/test_assistant.py` |
| A new list on the dashboard | Repository query with a keyset cursor, service, route returning `CursorPage`, hook in `src/hooks/queries.ts` | Add it to `test_dashboard_counts_equal_the_lists_they_link_to` |
| Switch to a real model | `backend/.env` (`LLM_PROVIDER`, `LLM_MODEL`, key); price in `config/model_pricing.json` with `verified_on` | `python ../eval/evaluation.py plan` before any paid run |

Questions to be ready for, with the honest answer and where the evidence is:

- **"Is it really cheaper?"** Not proven yet. The mock shows smaller prompts and fewer calls; cost needs the live run. (`results/comparison.json`, README Results)
- **"Why BM25 and not embeddings?"** 20 short keyword-heavy entries: no extra call or model, deterministic, testable. Embeddings would help paraphrases; that's on the next-week list.
- **"What if the LLM is down?"** A distinct fallback is returned and counted, never cached. Readiness reports the provider but stays green. (`tests/ai/test_assistant.py`)
- **"How do you stop medical advice?"** Medical questions never reach the model; they get a fixed referral. (`test_medical_questions_get_fixed_referral_without_llm`)
- **"Why is DB10231 not delayed?"** The sample CSV has no dispatch date for it, so it shows as "Dispatch date unavailable" rather than a guessed delay.
- **"What breaks at scale?"** Per-process budget, rate limit and cache; O(n) dashboard aggregates; unpaginated history. (`docs/RUNBOOK.md` section 5)
- **"How do staff sign in?"** Through an identity-aware proxy that forwards identity headers and a shared secret. The demo has no sign-in. (`docs/RUNBOOK.md` section 2)
