# Runbook

How to run Daily Brew's support console outside the local demo. Everything here was exercised in tests or
locally (see `docs/IMPLEMENTATION_STATUS.md`); nothing has been deployed. Items marked **Decide** need an
owner's decision before real customer data is loaded.

## 1. Environments

| `APP_ENV` | Use | What it allows |
|---|---|---|
| `demo` (default) | Local demo on fixture data | `AUTH_MODE=none` (every request is a demo admin), auto-migrate, auto-seed from `data/*.csv`, pinned `AS_OF_DATE`, mock LLM, `/docs` |
| `test` | Automated tests | Same as demo, configured by the tests |
| `production` | Real staff, real data | Refuses to start unless every check below passes; `/docs` and `/openapi.json` are off |

The app refuses to start in production (`UnsafeConfigurationError`, listing every problem) if any of these
hold: `LLM_PROVIDER=mock`, no key for the chosen provider, `AUTO_SEED=true`, `AUTO_MIGRATE=true`, `AS_OF_DATE`
set, `ENABLE_EVAL_API=true`, `AUTH_MODE` not `gateway`, empty `AUTH_GATEWAY_SECRET`, `DATABASE_URL` pointing at
the demo `daily_brew.db`, `CORS_ORIGINS` containing `*`, or `LLM_DAILY_BUDGET_INR=0` (no spend ceiling).

Minimal production environment (values are placeholders; inject secrets from your secret store, never a file in
the repo):

```dotenv
APP_ENV=production
DATABASE_URL=sqlite:////srv/daily-brew/data/support.db
CORS_ORIGINS=["https://support.example.internal"]
AUTO_SEED=false
AUTO_MIGRATE=false
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash-lite
GEMINI_API_KEY=<from secret store>
LLM_DAILY_BUDGET_INR=50
CHAT_RATE_LIMIT_PER_MINUTE=20
AUTH_MODE=gateway
AUTH_GATEWAY_SECRET=<from secret store>
AUTH_LOGOUT_URL=/oauth2/sign_out
FRONTEND_DIST_DIR=/srv/daily-brew/frontend/dist
```

## 2. Staff access

Authentication is delegated to an identity-aware proxy (oauth2-proxy, Google IAP, Cloudflare Access…). The
proxy signs staff in and forwards, on every request:

- `X-Gateway-Secret`: the shared `AUTH_GATEWAY_SECRET` (compared in constant time). Requests without it get 401.
- `X-Forwarded-Email`: the staff identity (`AUTH_USER_HEADER` to rename).
- `X-Forwarded-Groups`: comma-separated groups. `support-agents` → agent, `support-admins` → admin
  (`AUTH_AGENT_GROUP` / `AUTH_ADMIN_GROUP`). Staff in neither group get 403.

Agents use orders, tickets, the dashboard and Brew Buddy. Admins additionally see Settings, `/api/metrics` and
evaluation results. The proxy must strip these headers from incoming client requests, and the app must only be
reachable through the proxy (bind to a private interface). `POST /api/public/chat` is the customer-facing chat:
no staff auth, answer text only, rate-limited per client address; put the website channel's own limits in front.

## 3. Release procedure

1. Build the console: `cd frontend && npm ci && npm run build` (serve `frontend/dist` via `FRONTEND_DIST_DIR`
   or any static host that proxies `/api`).
2. Install the backend: `pip install -r backend/requirements.txt` into a fresh virtualenv.
3. **Migrate as a separate step, before the new version takes traffic.** From `backend/`:
   ```bash
   python scripts/db.py status          # {"status": "behind" | "current" | ...}
   python scripts/db.py upgrade         # SQLite: writes a backup next to the DB first, then migrates to head
   ```
   The app never migrates at startup in production. `/api/health/ready` returns 503 until the schema is current.
4. Start the server (one worker; see section 5):
   ```bash
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --no-access-log
   ```
   The app already disables uvicorn's access logger at startup because it prints query strings (phone
   numbers); `--no-access-log` keeps that true even if logging is reconfigured.
5. Check `GET /api/health/live` (process up) and `GET /api/health/ready` (database answers, schema current,
   LLM provider status reported but not fatal) before switching traffic.

**Rollback.** Redeploy the previous build. If the release included a migration, stop the app and either
`python scripts/db.py downgrade <revision> --yes` (can drop columns added later) or restore the pre-migration
backup (section 4). Revisions: `0001` initial schema, `0002` adds `shipped_at` and its indexes, and `0003` adds the daily chat ledger. Back up first. Downgrading below `0003` removes the ledger. Reconcile any current-day usage before enabling paid chat after a restore or rollback.

## 4. Backup and restore (SQLite)

- `python scripts/db.py backup [PATH]` takes a consistent copy with SQLite's online backup API while the app is
  running. Without a path it writes `<name>.backup-<UTC timestamp>.db` next to the database.
- `python scripts/db.py restore PATH --yes`: **stop the app first.** Runs `PRAGMA integrity_check` on the backup,
  copies it beside the target, then atomically replaces the database file.
- Schedule a daily backup and copy it off the host. Backups contain customer names and phone numbers: store
  them encrypted with the same access controls as the database.
- Rehearse a restore into a scratch path before relying on it (`tests/test_migrations.py` does this on temp
  files; repeat it on the real host once).

**Decide:** backup frequency, off-host location, and how many copies to keep.

## 5. Scaling limits and what is per process

These live in process memory. They are correct for one worker and reset on restart:

| Item | Effect with N workers or after a restart |
|---|---|
| Chat rate limit (`CHAT_RATE_LIMIT_PER_MINUTE`) | Per worker, so up to N × limit per staff member or client. |
| Answer cache | Per worker; cold after a restart. |
| `/api/metrics` counters | Per worker; reset on restart. |

Keep one worker until rate limits are shared. The daily chat budget is already shared by processes
using the same persistent database and allowance. Keep a consistent configuration across workers.
The 100,000-order rehearsal in `docs/evidence/after/bench_100k_paged.json` measured 5.46 ms p95
for the first 25 orders of a 500-order customer. The history count still grows with that customer's
total. Dashboard aggregates grow with the whole database.

## 6. Logs, privacy and retention

- Logs are JSON lines on stdout. Each request logs the route template (`/api/orders/{order_id}`), status and
  duration, never the path values or query string. Chat logs record message length and route, never the text.
  SQL parameters are not logged; unhandled errors log the route template and exception type only. API keys are `SecretStr` and are
  never logged or sent to the browser.
- The database holds customer names, phone numbers and ticket messages. The console never sends messages:
  agents copy suggested replies into the real channel.
- Reply drafts live only in the agent's browser tab (`sessionStorage`) and are cleared at sign-out.

**Decide:** log retention (suggest 30 days), ticket and order retention, and who may export data.

## 7. Brew Buddy operations

- Provider failures return a fixed fallback and are counted; they are never cached. `/api/health/ready` shows
  the provider status without failing readiness, because fallbacks still answer.
- Migration `0003` stores one `chat_spend` row per India calendar day, with no customer data. Before
  a live chat call an atomic conditional write reserves the estimated maximum cost in millionths of
  a rupee. The estimate uses UTF-8 bytes plus 128 framing tokens, the configured output limit and
  all attempts. Unpriced calls and calls that do not fit the remaining allowance get a fallback.
  Cached and fixed replies remain available. Successful usage replaces the hold. Confirmed unbilled
  failures release it. Unknown billing or crashes leave the hold in place for that day. Reconcile
  against provider billing when investigating a discrepancy. The UI includes outstanding reservations.
- This is an application estimate. Keep prices and FX current and configure a provider-side cap
  where available. `LLM_DAILY_BUDGET_INR=0` disables the guard outside production only.
- Paid evaluation is CLI-only and needs an explicit spend limit:
  `python ../eval/evaluation.py plan` (worst case), then
  `python ../eval/evaluation.py run --provider gemini --max-spend-inr 5 --yes`. `ENABLE_EVAL_API` must stay off in
  production (the app refuses to start otherwise).

## 8. Incident checklist

| Symptom | Check | Action |
|---|---|---|
| Console shows "not ready" / 503 from `/api/health/ready` | `python scripts/db.py status` | Run the pending migration (section 3) |
| Everyone gets 401 | Proxy forwarding `X-Gateway-Secret`? Secret rotated on one side only? | Align the secret in both places, restart |
| A staff member gets 403 | Their groups header | Add them to `support-agents` / `support-admins` |
| Brew Buddy answers only with fallbacks | `/api/metrics` → `brew_buddy.provider_status`, `spent_today_inr` | Provider outage or budget reached; raise the budget only with approval |
| Database corrupted | `PRAGMA integrity_check` | Stop the app, restore the latest good backup (section 4) |
