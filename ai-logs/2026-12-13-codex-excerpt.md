# Codex · 13 December 2026

Selected messages copied from the final local review. Intervening tools and messages are omitted.
This excerpt covers only the final pass. See the [transcript index](README.md) for the earlier build and later benchmark.

**User**

> ok this is the last and final changes we are making
> do it all now and make it production ready now
>
> follow the 2 pdfs present and make it as required
> run the test cases
> fix any visible issue and do it all neatly
> this is our final change

**User selection on provider use**

> Keep model calls offline

**Codex**

> The first container test caught a packaging mistake. The image included the local demo environment and database, so production startup correctly refused the demo clock. I’ll restrict the image to the files it needs, rebuild it, and check the contents before testing startup again. Nothing was published.

**Codex**

> The rebuilt image now excludes the local environment, database, and virtualenv. It started with a read-only filesystem against PostgreSQL and passed checks for readiness, the console, and staff access using test identities. I’m rerunning the suites after the last cache and Settings fixes.

**Codex**

> The latest run passed 352 backend tests, 50 frontend tests, and 58 browser tests. The two new backend cases check that formatted phone numbers stay out of the answer cache, even when they appear in a provider reply. I’m updating the runbook and submission notes to separate verified results from the work that still needs a real provider or deployment.

## Follow-up on the first hosted CI run

**User**

> ok fix the github actions failure and all the remaining issues you can, run the tests and push the changes to github

**Codex**

> I reproduced GitHub’s exact 3px overflow. The delayed-shipment badge forces a long label onto one line, and the runner’s wider font pushes it past the edge. I’ll let the label wrap and add a regression test that checks it stays inside the row. I also spotted a clipped search hint at 320px.

**Codex**

> The new regression test failed by exactly 3px before the fix and now passes. I also found that the “blind” grading command showed the answer route and source IDs, which could reveal which version wrote an answer. I’ll hide those details in blind mode, show the grading criteria, and save each manual grade as it’s entered.

**Codex**

> All 355 backend and integration tests, 50 frontend tests, and 59 Chromium tests passed locally. I checked the 320px screenshots too. The search hint is fully visible, and the delay label fits in both the queue and the order details. I’m refreshing the repository screenshots and checking the submission notes before pushing.
