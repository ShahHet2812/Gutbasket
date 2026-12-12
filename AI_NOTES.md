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

## A decision I made myself, against the AI's suggestion

> _To complete:_ write about one decision that **you** made against the AI's suggestion, in your own words.
> Only include something that genuinely happened in your sessions. Candidates from this project, if they match
> your experience: keeping `baseline.py` as the starter code instead of letting the AI rewrite it; pinning
> `AS_OF_DATE` to the dataset snapshot rather than using the real clock; using hand-written BM25 instead of an
> embeddings API; or treating "exactly 7 days" as not delayed.
