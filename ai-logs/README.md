# AI session logs

These are project messages copied from local session history. They show the original requests, failed checks, corrections and changes of plan. Earlier messages describe the state at that time. See the [current results](../README.md#results) and [walkthrough](../docs/WALKTHROUGH.md) for the final measurements.

| Source | What the export covers |
| --- | --- |
| [Cursor · 10–13 December](cursor.md) | Original build prompt, opening responses, build and hardening reports, follow-up reviews. Eleven selected messages. |
| [Codex · 12–13 December](codex.md) | Ninety user messages, selections, progress updates and replies through the request to prepare submission materials. Includes the review, fixes, CI, Free-tier run and AI grading. |
| [Short Codex excerpt](2026-12-13-codex-excerpt.md) | A quick route to the mobile overflow and blind grading fixes. These messages also appear in the longer record. |

## Where to look

- Codex messages 55–64 cover the failed hosted test and correction. Compare [AI notes, case 9](../AI_NOTES.md) with the [regression test](../frontend/e2e/responsive.spec.ts).
- Messages 67–78 cover cost options, the Free-tier restriction and the benchmark. Messages 79–85 cover the separate AI review.
- The [benchmark archive](../results/runs/20261213T084927Z-1fca9f/) contains the actual model outputs. No grades were inferred from the conversation.

## Scope and privacy

Only project conversation text is included. The Cursor record selects prompts and user-facing replies. The Codex record includes progress messages and formats the question picker as question and answer text. Some Cursor reports were pasted into Codex and appear twice.

Tool traffic, automated notices, environment metadata and local file references are omitted or redacted. Paths, contact details and sensitive values are removed where applicable. Formatting and trailing whitespace were normalised. These extracts do not claim to reproduce every intermediate event or any unavailable separate session. All timestamps are in India time.
