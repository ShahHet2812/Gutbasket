# AI_NOTES.md

I built this with an AI coding agent. These are real cases from this project where its first attempt was wrong or weaker than it should have been, how each was caught, and what changed. Each one has a regression test.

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

## Smaller issues worth a mention

- **Misleading mock costs.** The evaluation's first comparison table showed a ₹ cost and output tokens for the mock run. Those were derived from canned mock answers, so they looked like measurements but meant nothing. Mock runs now report output tokens, latency and cost as `n/a`, in both the JSON and the table, and a test enforces this.
- **Anger detection on acronyms.** A "3+ capital letters means shouting" rule would have flagged "IPL" as anger. The rule now needs words of 4+ capital letters.

## A decision I made myself, against the AI's suggestion

> _To complete:_ write about one decision that **you** made against the AI's suggestion, in your own words.
> Only include something that genuinely happened in your sessions. Candidates from this project, if they match
> your experience: keeping `baseline.py` as the starter code instead of letting the AI rewrite it; pinning
> `AS_OF_DATE` to the dataset snapshot rather than using the real clock; using hand-written BM25 instead of an
> embeddings API; or treating "exactly 7 days" as not delayed.
