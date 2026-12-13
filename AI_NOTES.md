# AI_NOTES.md

I built this with an AI coding agent. These are real cases from this project where its first attempt was wrong or weaker than it should have been, how each was caught, and what changed. Each one names the test or check that now guards it.

## 1. Synthetic data: one customer had 434 of the 1,000 orders

**What happened.** To make repeat customers realistic, the first version of `scripts/generate_data.py` picked customers with a heavy-tailed (Pareto-style) weighting. The CSV looked fine at a glance and the import succeeded.

**How it was caught.** I checked the distribution with a quick count of orders per phone number. A single customer had 434 orders, which is unrealistic and would have made phone search, the "newest first" history and the dashboard look odd during the demo.

**Fix.** Customer weights now come from a small bounded set (1–5), giving 1–25 orders per customer. `test_generated_dataset_covers_required_cases` asserts that no customer has more than 25 orders, so this can't come back silently.

## 2. Medical detection matched "liver" inside "delivery"

**What happened.** The first medical-intent regex matched keywords as plain substrings. "How long does delivery take?" contains "liver", so it was treated as a medical question and `kb-003` (health and safety) was forced into the prompt.

**How it was caught.** While checking which KB entries each eval question retrieved, I saw a health-safety source on a delivery question.

**Fix.** Keywords now match on word boundaries (`\b…\b`). There are tests that "delivery" (and "heartfelt", "tablespoon") are not medical, while "Is coffee bad for my liver?" still is.

## 3. Off-topic questions passed the retrieval confidence threshold

**What happened.** "What's the weather in Mumbai?" was retrieved with enough confidence to go to the LLM. The tokenizer kept single-character tokens such as the "s" from "what's", and that matched lots of KB text. The original threshold (`min_score` 2.0) was too low to stop it.

**How it was caught.** I tried a handful of off-topic questions beyond the IPL one in the eval set. The weather question was routed to the LLM with unrelated sources.

**Fix.** Tokens must now be longer than one character, contraction fragments are stopwords, and `RETRIEVAL_MIN_SCORE` was raised to 3.0. I checked that every genuine KB question in the eval set still clears the threshold. Tests cover off-topic and unsupported questions (IPL, weather, the Ahmedabad café) staying below it.

## 4. The E2E setup deleted the test database under the running server

**What happened.** In the second pass the agent made each Playwright run start from a fresh database by deleting the temp SQLite file at the top of `playwright.config.ts`. Playwright loads that file again in every worker process, so the delete also ran after the test server had started and opened the file.

**How it was caught.** The next E2E run failed 10 tests, and the server log showed `500 no such table: tickets`. The tests themselves were fine; the database had vanished underneath them.

**Fix.** The delete runs only in the main process (`TEST_WORKER_INDEX` unset), with a comment saying why, and `AGENTS.md` now carries the rule. The full E2E suite (46 tests) is the guard: it fails immediately if this comes back.

## 5. A discarded reply draft kept flagging the next edit as stale

**What happened.** Reply drafts remember which suggestion they started from, so the agent is warned if the order changed underneath them. After discarding an old draft, the next edit still carried the old starting point and showed the "order changed" warning on a fresh draft.

**How it was caught.** In review of the draft code, before it was committed. No test covered the reset-then-edit path at the time, which is why one was added.

**Fix.** The starting point is reset along with the text. `TicketsPage.test.tsx › flags a draft started from an older suggestion` now discards a stale draft, types again and checks that the warning is gone; with the old behaviour put back, that test fails.

## 6. Unhandled errors logged the raw request path

**What happened.** Request logs had been switched to route templates (`/api/orders/{order_id}`) so order IDs and phone numbers stay out of logs, but the unhandled-error handler still logged `request.url.path`, for example `/api/orders/DB10231`.

**How it was caught.** Checking every log call against the privacy rules while writing `docs/RUNBOOK.md`.

**Fix.** The handler logs the matched route template and the exception type. `test_unhandled_errors_log_route_template_and_type_only` raises an error whose path and message contain an order ID and a phone number and checks neither reaches the log.

## Smaller issues worth a mention

- **Misleading mock costs.** The evaluation's first comparison table showed a ₹ cost and output tokens for the mock run. Those were derived from canned mock answers, so they looked like measurements but meant nothing. Mock runs now leave output tokens, latency and cost empty (`null`), the table and the Analytics page show "Unavailable (mock run)", and `test_baseline_and_evaluation.py` enforces this.
- **Anger detection on acronyms.** A "3+ capital letters means shouting" rule would have flagged "IPL" as anger. The rule now needs words of 4+ capital letters (`test_anger_detection`).

## 7. The PostgreSQL budget reservation looked unsuccessful

The initial implementation checked an affected-row count after an upsert. The PostgreSQL concurrency
test showed that a hold could be persisted even though the caller reported no successful reservation.
The implementation now uses `RETURNING` to get the accepted day. The integration test in
`backend/integration/test_postgres.py` races six requests against a ₹1 budget, each requesting ₹0.60.
Exactly one succeeds. Recording a charge twice leaves the first charge intact.

## 8. A local environment file entered the first container build

The production startup check rejected the demo clock. Inspecting the image file list showed that a broad
directory copy had included the developer environment and SQLite file. The corrected build copies only
application paths. The CI image job builds with dummy files present and checks they stay out. The
replacement image started against a temporary PostgreSQL database. Neither image was published.

## 9. A local browser pass missed a narrow-screen overflow

The initial browser run used the local system font. On GitHub Actions a long shipment badge extended
3 px beyond a 320 px viewport. The hosted trace identified the failing page. Repeating the measurement
with DejaVu Sans showed that the badge was wider than its row. It now wraps on both the dashboard
and order detail. The new wide-text test fails on the old layout and retains the zero-overflow rule.

## 10. Blind grading revealed routing clues

The original grading command hid the version name but printed the route and source IDs. Those clues
could tell the grader which version wrote the answer. Blind mode now shows only the rubric and answer
texts with A/B labels. A terminal test checks that route and source metadata stay hidden.

## A decision I made myself, against the AI's suggestion

**I made the live benchmark a requirement for submission.** After the offline tests passed, the
[Cursor report](ai-logs/cursor.md) said, “The live benchmark is optional” (message 06).
I decided to run both versions against Gemini before submitting.

My original brief asked for measured token counts and latency on the same 15 questions
([Cursor message 01, section 4.6](ai-logs/cursor.md)). The mock was useful for checking that
six questions skipped the model. It couldn't tell me how many tokens Gemini would generate
or how long the replies would take. Without those numbers, I couldn't compare response times
or estimate the cost per 1,000 questions from actual usage.

Codex also flagged this gap during review. Once I had a key, I asked it to “run the real gemini
benchmark now using the free tier only” ([Codex messages 14 and 70](ai-logs/codex.md)).
The [live run](results/runs/20261213T084927Z-1fca9f/comparison.json) recorded 15 baseline calls
and 9 optimised calls. Applying paid list prices to the measured usage gave an estimated
₹71.71 per 1,000 questions for the baseline and ₹10.95 for the optimised version.
