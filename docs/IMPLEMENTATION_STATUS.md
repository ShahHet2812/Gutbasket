# Implementation status

The phases below are chronological. For current evidence, see [the ledger](#ledger) and [submission guide](SUBMISSION.md).
States allowed: **Verified**, **Failed**, **Awaiting candidate**, **Awaiting environment**, **Not applicable**.
"Verified" means a command or test in this file was run and observed passing in this pass.

## Phase 0: baseline (before any change)

- Revision `6e76533`, clean working tree (no later human work to preserve).
- Machine: Linux 7.2.6 x86_64, 16 cores, 15 GB RAM. Python 3.12.3, Node 24.18.0, npm 11.16.0.
  FastAPI 0.115.6, SQLAlchemy 2.0.36, Pydantic 2.10.4, uvicorn 0.34.0, pytest 8.3.4, ruff 0.8.6, mypy 1.14.1.
- Fresh clone into `/tmp/db-fresh`, new venv, `pip install -r requirements-dev.txt`, `npm ci`, both servers
  started, first `/api/orders/search?q=9876500011` via the Vite proxy: **118 s** (80 s pip, 37 s npm ci).
  Returned Asha R with DB10233, DB10231, DB10938, DB10451.
- Checks at `6e76533`: pytest 214 passed; ruff, ruff format and mypy clean; ESLint 0 issues; Prettier clean;
  `tsc -b` clean; Vitest 29 passed; `vite build` OK (JS 284.36 kB / 89.88 kB gzip, CSS 26.91 kB);
  Playwright 35 passed.
- The historical Playwright server timeout did **not** reproduce here. See Phase 1 for config hardening.
- Before screenshots and API timings/query counts: `docs/evidence/before/` (`api_bench.json`).

## Phase 1: Playwright hardening

- `frontend/playwright.config.ts`: 127.0.0.1 everywhere (no IPv6 `localhost` ambiguity), explicit ports
  (`E2E_API_PORT` 8011, `E2E_WEB_PORT` 5174), throwaway temp-file DB, fails fast with a clear message if the
  backend venv is missing, readiness probe on `/api/health/live`, server logs piped. No global timeout raised.

## Phase 2: Part B (Brew Buddy)

Changed: `kb/` (kb-020/022/023 retired to `backend/tests/fixtures/kb_retired/`; 20 active entries),
`eval/questions.txt`, `eval/expected.md`, `backend/app/services/ai/{intents,assistant,cache,providers,pricing,
evaluation,factory,knowledge_base}.py`, `backend/baseline.py`, `eval/evaluation.py`, `config/model_pricing.json`,
`backend/app/api/routes/{brew_buddy,evaluation}.py`, `backend/app/schemas/brew_buddy.py`, tests under `backend/tests/ai/`.

- Routing: medical → fixed referral citing kb-003 (no call); medical + order → referral plus order next step;
  missing order → no call, asks for the DB number only when absent, apologises when angry, names the real
  channels, never claims a ticket; unsupported/off-topic → admits it, gives support path; provider failure →
  distinct fallback, recorded, never cached; daily ₹ budget → `budget_exhausted` fallback.
- Cache key = question + provider + model + prompt version + KB hash + locale + market + retrieved IDs; values
  stored without customer wording; questions containing phone numbers / order IDs / emails are not cached;
  hits are not paid calls; evaluation runs with the cache off.
- Accounting: attempts, successes, retries, skips, cache hits, failures counted separately; possibly-billed
  failures (timeout, malformed body) have `usage_source="unknown"` and `None` cost, which makes the run incomplete.
- Runs: `results/runs/<run_id>/` (manifest with input fingerprints, pricing source/date, FX source/date),
  atomic `latest.json` pointers, mock never replaces a live run, spend ledger, live runs require a spend limit
  and (CLI) `--yes`; worst-case plan via `python ../eval/evaluation.py plan`.
- Grades bound to the run: 30 grades, reason required for "bad", optional blind A/B mode; verdict requires
  lower cost AND ≥ good answers AND no critical (medical/order) regression.
- Mock rehearsal in an isolated temp dir: run, list, report OK (2026-12-12). Baseline 2,388.3 est. input
  tokens/question vs optimised 350.7 est.; 15 vs 9 provider calls. Estimates only; not a cost claim.
- Live run: `plan` refuses (no API key configured). **Awaiting environment + user authorisation.**

## Phase 3: Part C (orders and tickets)

Changed: `backend/app/models/{order,ticket}.py`, `backend/migrations/` (0001 initial, 0002 shipped_at + indexes),
`backend/app/db/{migrations,init_db,session}.py`, `backend/scripts/{db,init_db,generate_data,explain_queries}.py`,
`data/shipment_events.csv` (new, generated, `source=generated_fixture`), `backend/app/services/orders/*`,
`backend/app/services/tickets/*`, `backend/app/repositories/*`, `backend/app/schemas/*`, routes.

- `orders.csv` / `tickets.csv` byte-identical (generator uses a separate RNG stream for dispatch events).
- Delay rule: shipped AND known `shipped_at` strictly older than 7 days; unknown dispatch reported separately
  ("dispatch_unknown"); originals (incl. DB10231) have no dispatch date. Snapshot counts: 47 delayed,
  8 shipped without dispatch date, 4 old orders recently dispatched (not flagged), 0 constraint violations.
- Search: full history, `created_at DESC, order_id DESC`; `matched_order_id` vs `latest_order_id`; AWB shared by
  several customers returns candidates (last 4 phone digits) instead of guessing.
- Tickets: keyset cursor pagination; latest order per phone via `ROW_NUMBER()` (one row per phone);
  `suggested_reply` resolves the latest order once (test counts window queries = 1); delay warnings for agents.
- API datetimes carry `+05:30`.

## Phase 4: production hardening (local)

- `APP_ENV` demo/test/production; production refuses unsafe config (`UnsafeConfigurationError`), hides docs.
- Staff gateway auth (shared secret, constant-time compare; groups → agent/admin), `/api/me`, admin-only
  settings/metrics/evaluation; public `/api/public/chat` returns the answer only; per-key rate limit.
- Logs: route template only, uvicorn access log disabled, SQL parameters hidden, unhandled errors log type only,
  chat logs length only.
- Alembic migrations, not at production startup; `scripts/db.py` status/upgrade (auto-backup)/downgrade
  (`--yes`)/backup/restore (`--yes`, integrity check)/seed (refuses production). Rehearsed in tests on temp files.
- `/api/health/live`, `/api/health/ready` (503 when schema not current), `/api/metrics` (bounded labels).
- Built frontend served with SPA fallback when `FRONTEND_DIST_DIR` is set.

## Phase 5: UI redesign (section 5)

Changed: `frontend/src/{index.css,App.tsx,types/api.ts,services/api.ts,hooks/queries.ts}`,
`frontend/src/utils/{format,drafts}.ts`, `frontend/src/components/{ui,styles,badges,OrderCard,ReplyEditor}.tsx`,
`frontend/src/layouts/AppLayout.tsx`, all six pages and their tests, `frontend/src/test/{fixtures,setup}.ts`,
`frontend/e2e/{workflows,responsive}.spec.ts`, `frontend/playwright.config.ts`. Backend: new
`/api/orders/flags/missing-tracking` (so every dashboard count opens a list with the same total).

- Tokens per brief (canvas/surface/espresso/ink/muted/divider, teal primary, accent, warn, error, focus ring
  #1569CB 3 px with a white inner ring on the dark rail because blue alone is < 3:1 on espresso). Georgia
  headings, 15 px body, ≥ 13 px metadata (Tailwind `text-sm`/`text-xs` resized), tabular numbers, 44 px controls,
  150 ms transitions, reduced motion honoured. Control borders use #7F847C (≥ 3:1 on surface and canvas).
- Navigation: 224 px espresso rail ≥ 1200 px; 64 px icon rail 768–1199 px (labels kept for screen readers);
  drawer < 768 px (Escape closes, focus returns to the menu button). Settings hidden for non-admin staff.
- Dashboard "What needs attention?", snapshot time, counts → filtered lists, exception queue.
  Orders: timeline, separate "Latest"/"Matched" labels, delayed / in transit / dispatch unknown / missing
  tracking states, shared-AWB picker, exception lists by `?view=`. Tickets: 340 px queue + reading pane, cursor
  "Show more", phone filter, drafts per ticket in sessionStorage (survive reload, stale-draft warning, discard
  confirmation, cleared at sign-out with a warning), copy reported only after the clipboard resolves, text selected
  as fallback, no Send button, mobile Back restores scroll and focus. Brew Buddy: narrow column, sticky multiline
  composer (Enter sends, Shift+Enter newline, IME-safe), route label, staff-only "How this answer was produced",
  offline label, budget line. Analytics: paired table with "Unavailable" + reason; old-format results refused.
  Settings: read-only sections.
- Bug found and fixed while running E2E: my new `fs.rmSync` of the E2E DB in `playwright.config.ts` also ran in
  worker processes and deleted the DB under the running server (500 "no such table"). Now main process only.
- Commands (2026-12-12): `npm run lint` 0 issues; `npm run format:check` clean; `npm run typecheck` clean;
  Vitest 47 passed (5 files); `npm run build` OK (JS 300.91 kB / 94.84 kB gzip, CSS 25.61 kB);
  `npx playwright test` 46 passed, 0 skipped, retries 0; `SCREENSHOTS=1` responsive run 37 passed →
  30 images in `docs/evidence/after/` (6 pages × 320/375/768/1024/1440) and README images in `docs/screenshots/`.
- Visual review of the after screenshots found two defects, both fixed: the AWB "Not available" placeholder
  broke mid-word in mono; "Open tickets" used a warning edge although it is routine work.
- Not done: automated axe scan (no new dependency added); manual screen-reader pass (Awaiting candidate).

## Phase 6: benchmarks and evaluation artefacts

Changed: `backend/scripts/bench_100k.py` (new), `backend/scripts/bench_api.py`, `docs/evidence/after/`,
`results/` (mock rerun), `.gitignore`, `backend/.env.example`.

- 100k run: `cd backend && TMPDIR=$PWD/.bench-tmp .venv/bin/python scripts/bench_100k.py --json
  ../docs/evidence/after/bench_100k.json` (temp dir removed afterwards). Throwaway DB: 100,000 orders, 20,000
  tickets, seed 7, built in 1.9 s, 44 MB, SQLite 3.45.1, Linux x86_64, 30 timed repeats after 3 warm-ups.
  Skew: one 500-order customer, 50 customers with 50 orders, 771 created_at ties, shared AWBs, 130 shipped
  without dispatch date, 58 shipped without AWB, misses for phone and order ID.
- Repository layer (one SQL statement each), median / p95 ms: 500-order history 2.55 / 3.17; typical history
  0.22 / 0.25; phone miss 0.20; order ID hit 0.19; AWB 0.23; delayed first page 0.38, after 2,000 rows 0.65;
  open tickets first page 0.31, after 2,000 rows 0.59; latest order for 25 phones 0.75; needing-attention count
  2.95; customers with multiple open tickets 2.78.
- HTTP (TestClient, includes serialisation), median / p95 ms: search 500-order customer 10.74 / 38.03; typical
  2.12; miss 1.74; order ID 1.89; shared AWB 2.11; delayed page 2.90 → 3.80 after 2,000 rows; tickets page
  3.70 → 3.89; suggested reply 2.01; dashboard stats 15.84; analytics 47.34; multiple-open 8.80.
- Plans (embedded in the JSON): every hot path is an index SEARCH. Two temp B-trees remain: AWB lookup sorts
  its (small) match set; latest-order-per-phone sorts the right part of ORDER BY per phone.
- Fixture API, before (`6e76533`) → after, median ms (queries): stats 2.46 (7) → 2.84 (8, adds the dispatch-
  unknown count); phone search 1.56 → 2.44; DB10231 1.69 → 1.88; AWB 1.68 → 1.91; miss 1.13 → 2.06; delayed
  1.80 → 3.12; tickets 2.75 → 3.36; suggested reply 1.91 (4) → 2.11 (3); multiple-open 2.66 → 2.92;
  analytics 2.47 → 2.74. Every route is 0.2–1.3 ms slower on 1,000 rows (auth, metrics and the extra fields);
  query counts unchanged except the two noted.
- Risks: analytics and stats are whole-table aggregates (O(n); 47 ms and 16 ms at 100k); order history is not
  paginated, so a 500-order customer costs 38 ms p95 over HTTP; both fine for this team, both listed in the
  README.
- Mock evaluation run at `9ca8f4b` (`20261212T174346Z-7a53f0`) was superseded in Phase 7 after the mock-pricing
  fix; it was never committed.

## Phase 7: CI, docs, verification fixes

Changed: `.github/workflows/ci.yml`, `docs/{RUNBOOK,SUBMISSION}.md`, `README.md`, `AGENTS.md`, `AI_NOTES.md`,
`ai-logs/README.md`, `backend/app/core/{config,errors}.py`, `backend/app/services/ai/{assistant,evaluation}.py`,
`backend/tests/{test_app.py,ai/test_assistant.py}`, `frontend/src/pages/BrewBuddyPage{,.test}.tsx`,
`frontend/src/pages/TicketsPage.test.tsx`, `frontend/src/test/setup.ts`, `frontend/e2e/workflows.spec.ts`,
`frontend/package{,-lock}.json`, `results/`, `docs/screenshots/`, `docs/evidence/after/`.

- Defects found while writing docs and inspecting screenshots, each fixed with a test that fails without the fix
  (checked by reverting): mock answers were priced from estimated tokens and charged to the daily budget
  (`test_mock_answers_are_not_priced_or_charged_to_the_budget`); unhandled-error logs carried the raw path
  (`test_unhandled_errors_log_route_template_and_type_only`); a discarded stale draft kept its old base
  (`TicketsPage.test.tsx › flags a draft started from an older suggestion`). Staff details now show readable
  latency and "no charge (offline mock)". Production refuses `LLM_DAILY_BUDGET_INR=0`.
- `npm ci` reported 3 vulnerabilities (2 critical, 1 moderate), all in the test runner (vitest 3.2.7 via
  tinypool and @vitest/mocker), none in the shipped bundle. Upgraded to vitest 4.1.12 (same Node 20 support);
  added `vi.clearAllMocks()` to the test setup because Vitest 4's `restoreAllMocks` no longer clears module-mock
  history. `npm audit`: 0 vulnerabilities. Backend dependencies were not audited (no `pip-audit` installed).
- Prices re-checked 2026-12-12 against https://ai.google.dev/gemini-api/docs/pricing: gemini-2.5-flash-lite
  $0.10 / $0.40 per 1M (output includes thinking), gemini-3.1-flash-lite $0.25 / $1.50; FX 92.573938 INR/USD
  from open.er-api.com (updated Sat, 12 Dec 2026 00:02 UTC). Both match `config/model_pricing.json`.
- Conversation screenshots switched to viewport captures (full-page capture of a scrolled chat stranded the
  fixed rail and composer mid-image).
- Mock evaluation rerun at clean revision `1cd67af`: run `20261212T180352Z-66c1ae`, complete. Baseline 2,388.3
  est. input tokens/question, optimised 350.7 est.; provider calls 15 vs 9; LLM rows carry no cost.
- CI workflow parsed locally and its evaluation step run locally into a temp dir (repo `results/` untouched).
  It has not run on a CI host because nothing was pushed.
- Final verification (2026-12-12), see the Ledger rows below for counts.

## Phase 8 · Review fixes on top of 9d30f4f

- The earlier phases describe earlier revisions. Phase 8 was evaluated before committing. No live provider calls.
- Added 11 regression cases to `backend/tests/ai/test_assistant.py` and observed them fail before fixing
  tracking requests, unopened storage, origin questions, coupon tone, cache isolation and pre-call budget checks.
  Changes in `backend/app/services/ai/{intents,assistant,cache,providers,factory,budget}.py`.
- `backend/migrations/versions/0003_chat_spend.py`, `app/models/chat_spend.py`, config and app startup wire
  durable daily chat reservations. Eight contending requests, restart, midnight, provider errors and
  token accounting covered. Tested SQLite only. See RUNBOOK for release and rollback.
- Order repository, service, schemas and routes now return bounded history pages. Frontend API, query hooks,
  OrdersPage and tests cover Show more and immediate matching previews. BrewBuddyPage shows reservations
  and accurate support instructions. Tests cover timestamp ties and new rows inserted between pages.
- Ran `python -m pytest -o addopts='' -q` without polling overrides, `ruff check .`, `ruff format --check .`
  and `mypy app baseline.py scripts`. One warning about Starlette's deprecated AnyIO alias.
- From frontend ran `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test`, `npm run build`
  and `SCREENSHOTS=1 npm run test:e2e` on ports 18112/15178. Used existing dependencies.
- `python scripts/bench_100k.py --json <temporary-output>` recorded 4.04 ms median and 5.46 ms p95 for
  the first 25 of 500 orders over in-process HTTP. Saved as `docs/evidence/after/bench_100k_paged.json`.
- `python ../eval/evaluation.py run --provider mock` gave 2,388.3 vs 349.4 estimated mean input tokens,
  15 vs 9 simulated calls. Updated README, RUNBOOK and SUBMISSION. The live plan check found no Gemini
  key. The offline upper-bound calculation with repository pricing was ₹4.20 rounded, before prior spend.
  Recalculate with the configured provider and approved limit before any paid run.

## Phase 9 · Dispatch estimates and local verification

- `backend/app/services/orders/service.py` and `schemas/orders.py` expose a separate order-age warning
  on shipped orders missing dispatch time. Confirmed counts still use only real dispatch timestamps.
- Updated `frontend/src/components/badges.tsx`, order types, queue copy and fixtures. The API checks
  cover DB10231, a newer order, exact threshold, one second over, recent dispatch and delivered status.
  The UI test and Playwright AWB workflow check both the warning and its separation from confirmed delays.
- Backend commands from Phase 8 passed again with 346 tests and one existing Starlette warning.
  The offline-only instruction still applies. No model API calls, remote uploads or deployments.

- Frontend lint, format, typecheck, Vitest, production build and Playwright passed.
- From a clean `de46697`, `python ../eval/evaluation.py run --provider mock` completed run
  `20261212T184205Z-b562ec`. Verified the active results and archived comparison agree. Both variants
  processed 15 questions with zero failures and 15 vs 9 simulated calls. Estimated input averaged
  2,388.3 vs 349.4 tokens per question. Costs, latency, output usage and grades remain unavailable.

## Phase 10 · Local release verification, 13 December 2026 IST

Source `96c12aa` follows `47592f4`. The evidence commit changes documentation, screenshots and mock results only.

- **Database and cost controls.** `backend/migrations/versions/0004_operations.py` adds individual
  charge holds and runtime state. `app/core/shared.py` shares counters, a bounded answer cache and rate
  windows on PostgreSQL. `app/services/ai/budget.py` uses a returned row for atomic admission.
  A six-way PostgreSQL race exposed the previous row-count error. In `SettingsPage.tsx`, a gateway
  admin can reconcile a stale hold against verified provider charges. No automatic uncertain refunds.
- **Support and privacy.** The ticket aggregation and CSV loader work on both engines. The PostgreSQL
  suite runs the real dashboard, history, flags and reply endpoints with generated data. Cache checks
  cover formatted phone numbers in requests and replies. Analytics tables have labelled keyboard
  scrolling after axe flagged a narrow-screen failure.
- **Backend.** With the backend virtualenv, PostgreSQL driver and a temporary PostgreSQL 16 database
  named `brew_test` selected through `TEST_POSTGRES_URL`, ran `ruff check .`, `ruff format --check .`,
  `mypy app baseline.py scripts` and `python -m pytest tests integration -o addopts="" -q --tb=short`.
  All 352 passed. One Starlette TestClient warning concerns a deprecated AnyIO alias.
- **Frontend.** In `frontend/`, ran `npm run lint`, `npm run format:check`, `npm run typecheck`,
  `npm test`, `npm run build`, `npm run test:e2e`, then `SCREENSHOTS=1 npm run test:e2e`.
  All exited zero. The two 58-test runs include 12 axe checks. These do not establish full WCAG compliance.
- **Packaging and recovery.** `docker build -t daily-brew:local-final .` and
  `BREW_ENV_FILE=/dev/null docker compose -f deploy/compose.yaml config -q` passed. An initial image
  copied the local demo environment. The corrected image excludes it, the SQLite file and virtualenv.
  Ran `python scripts/db.py upgrade` and `expire-runtime` in the read-only non-root image.
  Production-mode TestClient probes returned 200 for readiness and the SPA, 401 for anonymous
  dashboard stats and 200 for stats, Analytics and Settings with fixture gateway headers.
  The provider key was a dummy value. No provider call or real login took place.
  Rehearsed `deploy/backup.sh` and `pg_restore` to a separate PostgreSQL database, checking
  a synthetic sentinel record. No host schedule, live data or external infrastructure was configured.
- **Assignment.** `python ../eval/evaluation.py run --provider mock --results-dir "$PWD/../results"`
  in `backend/` produced run `20261212T190524Z-a1851c` at clean `96c12aa`. Latest and archived
  comparisons match. Both completed 15 questions with zero failures. The mean estimated input
  was 2,388.3 versus 349.4 tokens and simulated attempts were 15 versus 9. The user chose offline
  model calls. There is no measured saving, latency, output token count or quality score.
  The original offline recording showed Parts B and C, the mock table and a corrected tracking mistake. Phase 14 covers the current video.
  A role description accompanied the assignment. The assignment permits Part C in place of Part A.

## Phase 11 · GitHub Actions and grading, 13 December 2026 IST

- The [first hosted run](https://github.com/ShahHet2812/Gutbasket/actions/runs/49084744270) passed backend, PostgreSQL and image jobs. One browser test measured a 323 px dashboard at a 320 px viewport. The no-wrap delay badge extended beyond the viewport with DejaVu Sans. The regression in `frontend/e2e/responsive.spec.ts` reproduced the 3 px failure before the change. It now checks the queue and order detail with the wider font, including text fit and row padding.
- `frontend/src/components/badges.tsx` wraps long badges within their row. `DashboardPage.tsx` stacks the search field and button on narrow phones. Verified at 320 px on all six pages with the wider font. The original zero-overflow threshold, test retries and CI checks are unchanged.
- `eval/evaluation.py` and `backend/app/services/ai/evaluation.py` show the rubric, hide route and source details in blind mode, and save grades atomically after each answer. Three terminal tests in `backend/tests/ai/test_grading_cli.py` use throwaway offline runs. They cover resuming after EOF, preserving diagnostic mode, quitting and rejecting grades from a different run. No candidate grades were entered.
- Backend checks from `backend/` passed with `ruff check . ../eval/evaluation.py`, `ruff format --check . ../eval/evaluation.py`, `mypy app baseline.py scripts` and `python -m pytest tests integration -o addopts='' -q --tb=short` against a temporary PostgreSQL 16 instance. The existing Starlette TestClient deprecation warning remains.
- In `frontend/`, lint, format, typecheck, Vitest and build passed. `E2E_BROWSER_CHANNEL=chromium npm run test:e2e` and `SCREENSHOTS=1 npm run test:e2e` on Google Chrome both passed. Dashboard images were refreshed.
- From clean `bfc8a54`, `python ../eval/evaluation.py run --provider mock` produced `20261213T082337Z-7af904`. The active and archived comparisons match. Each version completed all 15 questions. Means were 2,388.3 and 349.4 estimated input tokens, with 15 and 9 simulated calls. The next assignment step is a separately authorised real run and personal grading.

- [Hosted run 49086912558](https://github.com/ShahHet2812/Gutbasket/actions/runs/49086912558) passed on `3f15c1b`. All four jobs succeeded, including the original 320 px dashboard check and the new wide-font test. The job logs reported 353 backend, 2 PostgreSQL, 50 frontend and 59 browser tests. After this run, checkout, Python setup, Node setup and artifact upload moved to v6 to address GitHub’s Node 20 action warnings.

## Phase 12 · Free-tier Gemini comparison and AI review, 13 December 2026 IST

- The project owner confirmed Free tier for Gemini 3.1 Flash-Lite. The [paired run](../results/runs/20261213T084927Z-1fca9f/manifest.json) used clean source `72e8ba3`. A separate runner used the repository’s question timers, provider, routing and comparison logic with 12.3-second request spacing outside the timers. All 24 requests succeeded without retries. Six optimised replies followed deterministic routes. The cost columns estimate paid list prices from actual token counts.
- [Codex reviewed all 30 saved answers](../eval/reviews/20261213T084927Z-1fca9f.md) using `eval/expected.md` and `kb/`. The [structured review](../eval/reviews/20261213T084927Z-1fca9f.json) includes hashes of the exact answer strings. The README reports AI and human scores separately. The human verdict remains pending, and no additional Gemini requests were made for grading.
- Verified all 30 answer hashes, mapped decisions, local links and the archived and published provider records. In `backend/`, `python -m pytest tests/ai/test_baseline_and_evaluation.py tests/ai/test_grading_cli.py` passed 30 tests on isolated data, with one Starlette deprecation warning.

## Phase 13 · Walkthrough and session records, 13 December 2026 IST

- Recorded the earlier caption-only walkthrough and transcript with a temporary seeded SQLite database and the offline chat provider. Analytics loaded the saved live comparison from Phase 12. The recording shows the AI scores independently of pending human grades. No benchmark was rerun.
- Played through the capture sequence in Chrome and checked the encoded H.264 frames and timing. That earlier recording included a replay of the old single-line badge at 323 px and the corrected page at 320 px on the same 320 px viewport.
- Regenerated the five Analytics widths under `docs/evidence/after/` and the desktop and mobile copies under `docs/screenshots/`. In `frontend/`, `SCREENSHOTS=1 npm run test:e2e -- responsive.spec.ts -g 'analytics has no horizontal overflow|wide text at 320px'` passed all six tests. In `backend/`, `python -m pytest tests/ai/test_baseline_and_evaluation.py tests/ai/test_grading_cli.py` passed 30 tests with one Starlette deprecation warning.
- Added [redacted project transcripts](../ai-logs/README.md), updated the previous excerpt, and reconciled README, AI_NOTES and SUBMISSION with the live run. The exports preserve the candidate’s Free-tier instruction. Personal motivation and grades were left to the candidate.

## Phase 14 · Narrated walkthrough, 13 December 2026 IST

- Replaced [the MP4](Daily-Brew-Walkthrough.mp4) at its existing public path. The 4:42 recording includes English AI narration, on-screen labels and 14 chapters. Updated the README, [submission guide](SUBMISSION.md) and [timestamped transcript](WALKTHROUGH.md), and added [English subtitles](Daily-Brew-Walkthrough.en.srt).
- Captured the support console and Brew Buddy with a temporary database and the offline provider. Analytics shows the saved Gemini comparison from Phase 12. The AI review and pending human review are labelled separately.
- Decoded the complete recording with `ffmpeg -v error -xerror -i docs/Daily-Brew-Walkthrough.mp4 -map 0:v:0 -map 0:a:0 -f null -`. Checked the 1080p H.264 video, AAC narration, chapter times, all 37 subtitle cues and the corresponding transcript rows. Ran `git diff --check`.

## Ledger

| Requirement | State | Evidence path or test | Remaining action and owner |
|---|---|---|---|
| Backend tests | Verified | 353 local + 2 PostgreSQL passed, 0 skipped (Phase 11) | — |
| ruff / ruff format / mypy | Verified | clean on backend (Phase 11) | — |
| Frontend `lint && format:check && typecheck && test && build` | Verified | exit 0; Vitest 50 passed, JS 304.58 kB / 95.91 kB gzip (Phase 11) | — |
| Dependency review of current frontend lockfile | Awaiting environment | earlier review preceded axe installation | verify current release dependencies |
| Backend dependency review | Awaiting environment | no current audit result | include PostgreSQL dependencies in release review |
| Playwright `npm run test:e2e` | Verified | 59 passed, 0 skipped, 0 retries (Phase 11) | — |
| Playwright `SCREENSHOTS=1 npm run test:e2e` | Verified | 59 passed, `docs/screenshots/`, `docs/evidence/after/` regenerated | — |
| Model prices and FX in `config/model_pricing.json` | Verified | re-checked 2026-12-12 (Phase 7) | re-check before a live run if older than 30 days |
| KB 5 originals + 15 added, unique IDs, facts consistent | Verified | `tests/ai/test_knowledge_base_retrieval.py` | — |
| 15 questions + matching rubric; BP question in regression tests | Verified | `test_question_set_and_rubric_match`, `test_medical_questions_get_fixed_referral_without_llm` | — |
| Routing table (medical, mixed, order, shipping, unsupported, failure, budget) | Verified | `tests/ai/test_assistant.py` | — |
| Cache key/versioning/privacy | Verified | `test_cache_*`, `test_questions_with_personal_data_are_not_cached` | — |
| Accounting + run artifacts + grades + verdict | Verified | `tests/ai/test_baseline_and_evaluation.py` | — |
| Mock rehearsal in isolated dir | Verified | command in Phase 2 | — |
| Previous offline rehearsal | Verified | run `20261213T082337Z-7af904` at clean source revision `bfc8a54` (Phase 11) | — |
| Live benchmark | Verified | `results/runs/20261213T084927Z-1fca9f/` | — |
| AI grades (30) | Verified | `eval/reviews/20261213T084927Z-1fca9f.md` | — |
| Human grades (30) | Awaiting candidate | `python ../eval/evaluation.py grade --blind` | candidate grades the live run |
| shipped_at migration + fixture + delay rule | Verified | `tests/test_flags.py`, `tests/test_migrations.py`, `tests/test_data_import.py` | — |
| Search tie-break / matched vs latest / ambiguous AWB | Verified | `tests/test_order_search.py` | — |
| Ticket N+1 / single resolution / cursor pages | Verified | `tests/test_tickets_dashboard.py` | — |
| Dashboard counts = list totals | Verified | `test_dashboard_counts_equal_the_lists_they_link_to` | — |
| Production config, auth, logs, probes, static serving | Verified | `tests/test_app.py` | real gateway/IdP: Awaiting environment |
| UI redesign (section 5) | Verified | Vitest 50, Playwright 59, `docs/evidence/after/` | — |
| WCAG 2.2 AA: reflow at 320 px, 44 px targets, focus, reduced motion | Verified | `e2e/responsive.spec.ts` | — |
| Automated axe checks | Verified | `e2e/accessibility.spec.ts`, six pages at 375 and 1440 px | — |
| Manual screen-reader pass | Awaiting candidate | — | NVDA/VoiceOver pass (candidate) |
| 100k benchmark, explain plans, after timings | Verified | `docs/evidence/after/{bench_100k,api_bench}.json` (Phase 6) | — |
| CI workflow file | Verified | `.github/workflows/ci.yml` parses; its eval step run locally | — |
| Hosted CI | Verified | [All four jobs passed on 9bba990](https://github.com/ShahHet2812/Gutbasket/actions/runs/49094324014) | Check the exact submission commit |
| Submission documentation | Verified | [Guide, evidence and live-round notes](SUBMISSION.md) | — |
| AI_NOTES cases 1–6 backed by tests | Verified | tests named in each case exist and pass | — |
| AI_NOTES personal decision | Awaiting candidate | [Live benchmark decision](../AI_NOTES.md) based on Cursor messages 01 and 06 and Codex messages 14 and 70 | Review the wording against your own reasoning |
| AI session logs | Verified | [Cursor and Codex project messages](../ai-logs/README.md) | review scope before submission |
| Walkthrough video | Verified | [Narrated MP4, subtitles and transcript](WALKTHROUGH.md) | recorded before human grading |
| Staff sign-in through a real gateway/IdP | Awaiting environment | gateway contract tested in `tests/test_app.py` | deploy behind oauth2-proxy or similar |
| Retention, backup schedule, log retention decisions | Awaiting candidate | `docs/RUNBOOK.md` sections 4 and 6 ("Decide") | business owner |
| Part A | Not applicable | brief: optional appendix | — |

## Next action

Finish grading and [review the decision wording](SUBMISSION.md#2-before-submitting), then check the final commit on GitHub and send the links to the company. Production sign-off is tracked separately above.
