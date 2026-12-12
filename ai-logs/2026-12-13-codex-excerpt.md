# Codex · 13 December 2026

Selected messages copied from the final local review. Intervening tools and messages are omitted.
This excerpt covers only the final pass. The original development sessions still need separate exports.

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
