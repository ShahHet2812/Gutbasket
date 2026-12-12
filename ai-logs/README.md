# AI session logs

This folder holds the exported transcripts of the AI coding sessions used to build this project, as the brief requires. Raw exports, unedited apart from redaction.

No logs are committed yet. These files must be real exports, not reconstructions or summaries.

## Checklist (candidate)

- [ ] Export every session used for this project (Cursor: chat menu → *Export*; Claude Code: `/export`; Codex: session history). Include both build passes: the first submission and the hardening pass.
- [ ] Save them here as `.md` or `.jsonl`, named by date and topic, for example `2026-12-10-build-session.md`, `2026-12-12-hardening-pass.md`.
- [ ] Redact before committing. Search each file for:
  - API keys and tokens (`AIza`, `sk-`, `gsk_`, `Bearer `, `_API_KEY=`, `AUTH_GATEWAY_SECRET`);
  - `.env` contents;
  - personal paths, usernames or email addresses you don't want public.

  Replace each with `[REDACTED]` and leave everything else as exported.
- [ ] Don't edit the content to look better. Mistakes and dead ends are part of the record, and `AI_NOTES.md` refers to some of them.
- [ ] Check every case in `AI_NOTES.md` appears in the exported logs.
- [ ] Commit the logs with the rest of the submission.

A quick redaction scan from the repo root:

```bash
grep -nE "AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{20,}|_API_KEY=[^ ]+|AUTH_GATEWAY_SECRET=[^ ]+" ai-logs/*
```
