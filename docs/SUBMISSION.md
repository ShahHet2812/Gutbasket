# Submission guide

[Public repository](https://github.com/ShahHet2812/Gutbasket) · [Narrated recording · 4:42](https://raw.githubusercontent.com/ShahHet2812/Gutbasket/main/docs/Daily-Brew-Walkthrough.mp4) · [AI session logs](../ai-logs/README.md) · [CI on main](https://github.com/ShahHet2812/Gutbasket/actions/workflows/ci.yml)

## 1. Evidence for the take-home

| Requirement | Where to check |
| --- | --- |
| Setup and project context | [Quick start and next steps](../README.md) and [agent instructions](../AGENTS.md) |
| Part B comparison | [15 Gemini pairs](../results/runs/20261213T084927Z-1fca9f/) and [table with cost formula](../README.md#results). All 24 model calls succeeded. Six questions used fixed replies. |
| Part B quality | [AI review](../eval/reviews/20261213T084927Z-1fca9f.md) covers 30 answers. Personal grades remain open. |
| Part C support tool | The recording shows both exception flags, search by phone, order ID and AWB, and a draft that survives a reload. The [100,000-order measurements](evidence/after/bench_100k_paged.json) cover paged lookup. |
| How AI was used | [Cursor and Codex logs](../ai-logs/README.md) and [ten corrections and the decision to require a live benchmark](../AI_NOTES.md). |
| Recording under five minutes | [4:42 MP4](Daily-Brew-Walkthrough.mp4) with English AI narration, on-screen captions, a [transcript](WALKTHROUGH.md) and [SRT subtitles](Daily-Brew-Walkthrough.en.srt). The Gemini table starts at 2:54 and the mobile layout mistake at 4:11. |

## 2. Before submitting

1. **Grade the 30 saved answers personally.** Use the [expected facts](../eval/expected.md) for each question. From the repository root with the backend environment installed, run the following. The commands work offline.

   ```bash
   cd backend
   .venv/bin/python ../eval/evaluation.py grade --blind --run 20261213T084927Z-1fca9f
   .venv/bin/python ../eval/evaluation.py report --run 20261213T084927Z-1fca9f
   ```

   Each decision is saved immediately. Enter `q` to pause and repeat the first Python command to resume. Give a reason for each bad answer. Use the resulting report for the human column in the README and discuss any regressions. Keep the AI review separate.
2. **Review the decision in [AI_NOTES.md](../AI_NOTES.md).** Check that the explanation of why you required a live run reflects your reasoning. It draws on your original measurement requirements and the later Gemini request.
3. **Check the final package.** Review the transcript scope, include any additional relevant sessions, and review the AI grading segment at 3:45 if you update the video after completing the human grades. Commit and push the grade files, report and documentation. Confirm that CI passes for that commit and that both public links work signed out.
4. **Send the repository and recording links** through the company’s submission channel. The transcripts are in the repository. Publishing to GitHub does not send the assignment to the company.

Deployment work is tracked separately in the [runbook](RUNBOOK.md) and [implementation ledger](IMPLEMENTATION_STATUS.md#ledger).

## 3. Live-round guide

Where to make the likely live changes, and how to check each one. Run the named tests, then the full suites.

| Change | Where | Check |
|---|---|---|
| Delay threshold (for example 5 days) | `DELAYED_THRESHOLD_DAYS` in `backend/.env`; the rule itself is in `app/services/orders/flags.py` (Python) and `OrderRepository` (SQL) | `pytest tests/test_flags.py`; the dashboard count and the delayed list still match |
| A new order status (for example `out_for_delivery`) | Reply template in `app/services/tickets/`; badge in `frontend/src/components/badges.tsx`; types in `frontend/src/types/api.ts` | `pytest tests/test_suggested_replies.py`; `npm test` |
| A new column | New Alembic revision in `backend/migrations/versions/` (never edit applied revisions), model, schema, TS type | `pytest tests/test_migrations.py`; `python scripts/db.py upgrade` on a copy |
| A new KB entry | `kb/kb-0NN.json` (the id matches the file name). There are 20 now; the brief's limit is 15 additions | `pytest tests/ai/test_knowledge_base_retrieval.py`; rerun the mock evaluation |
| A new intent or route for Brew Buddy | `app/services/ai/intents.py`, `assistant.py`; route label in `frontend/src/pages/BrewBuddyPage.tsx` | `pytest tests/ai/test_intents.py tests/ai/test_assistant.py` |
| A new list on the dashboard | Repository query with a keyset cursor, service, route returning `CursorPage`, hook in `src/hooks/queries.ts` | Add it to `test_dashboard_counts_equal_the_lists_they_link_to` |
| Switch to a real model | `backend/.env` (`LLM_PROVIDER`, `LLM_MODEL`, key); price in `config/model_pricing.json` with `verified_on` | `python ../eval/evaluation.py plan` before any paid run |

Questions to be ready for, with the honest answer and where the evidence is:

- **"Is it really cheaper?"** In the Free-tier run, provider usage implies ₹71.71 versus ₹10.95 per 1,000 questions at paid rates. Six fixed replies and shorter prompts explain the difference. Human quality grades are still pending. See the [live table](../README.md#results).
- **"Why BM25 and not embeddings?"** 20 short keyword-heavy entries: no extra call or model, deterministic, testable. Embeddings would help paraphrases; that's on the next-week list.
- **"What if the LLM is down?"** A distinct fallback is returned and counted, never cached. Readiness reports the provider but stays green. (`tests/ai/test_assistant.py`)
- **"How do you stop medical advice?"** Medical questions never reach the model; they get a fixed referral. (`test_medical_questions_get_fixed_referral_without_llm`)
- **"Why is DB10231 only an estimate?"** The sample order is over seven days old but has no dispatch date. Staff see “Estimated delay — verify dispatch” in its history and unknown-dispatch queue. The confirmed delay count uses actual dispatch dates only.
- **"What breaks at scale?"** SQLite keeps rate limits and cache per process. PostgreSQL shares them, with row locks on busy counters. Provider concurrency is still per worker. Whole-table dashboard aggregates grow with data size. Daily chat reservations are shared through the database. (`docs/RUNBOOK.md` section 5)
- **"How do staff sign in?"** Through an identity-aware proxy that forwards identity headers and a shared secret. The demo has no sign-in. (`docs/RUNBOOK.md` section 2)
