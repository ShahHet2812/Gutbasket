# Daily Brew walkthrough

[Play or download the MP4](https://raw.githubusercontent.com/ShahHet2812/Gutbasket/main/docs/Daily-Brew-Walkthrough.mp4) · [Repository copy](Daily-Brew-Walkthrough.mp4) · 2 minutes 17 seconds · English captions, no audio

The support demo runs locally on fictional orders. The brewing chat uses the offline provider. At **01:02** Analytics displays previously recorded Gemini 3.1 Flash-Lite results from 13 December 2026. The demo made no new Gemini requests.

## Caption transcript

| Start | Screen | Caption |
| --- | --- | --- |
| 00:00.0 | Daily Brew / support desk | The team starts with exceptions. These orders and tickets are fictional, frozen at 27 November 2026. |
| 00:06.0 | Confirmed delay | A confirmed delay needs a dispatch time more than seven days ago. The queue opens the exact order. |
| 00:13.3 | Search by courier reference | DL883201 finds Asha. Her latest order is packed, while the earlier shipment is the matched order. |
| 00:20.1 | A missing dispatch date | DB10231 is over seven days old. Its order date raises a warning without inflating the confirmed delay count. |
| 00:26.9 | Ticket T501 | Two open tickets need attention. The suggested reply uses the latest order and its actual status. |
| 00:35.6 | Edit before copying | An agent can clarify which order the customer means. The draft is separate for each ticket. |
| 00:41.2 | Human review | Copy places the reviewed text on the clipboard. The console never sends it to a customer. |
| 00:46.9 | Brew Buddy / offline | The baseline sends the whole knowledge base. Here BM25 selects relevant passages for the offline demo. |
| 00:55.5 | Order handoff | Tracking requests go straight to support. No model call is needed and the bot never guesses a location. |
| 01:02.4 | Saved live run / 13 Dec 2026 | These are recorded Gemini 3.1 Flash-Lite results. Both versions answered the same 15 questions with caching off. |
| 01:10.2 | Smaller prompts | Mean input fell from 2,784.3 to 319.3 tokens per question. Mean output fell from 52.3 to 25.7. |
| 01:17.5 | Six questions skipped the model | Two medical, two order and two off-topic questions used fixed replies. That left 9 calls instead of 15. |
| 01:25.0 | Time per question | Mean latency fell from 4.40 to 1.00 seconds. One 17-second baseline answer pulled up its average. |
| 01:32.0 | Free tier / paid price estimate | At paid rates, 1,000 questions would cost about ₹71.71 versus ₹10.95. The run used the Free tier. |
| 01:40.0 | Codex review / human grades pending | Codex graded all 30 answers against the rubric. It marked four more answers good in the optimised run. |
| 01:48.0 | A shared miss / question 7 | Both answers correctly ruled out stacking offers. Neither gave the required 10% first-order discount. |
| 01:55.2 | A bug caught by GitHub Actions | The local font hid the overflow. Replaying the old rule with wider text reveals the extra width. |
| 02:02.5 | Regression test / 320 px | The test checks both the badge and the page width. It fails if either starts overflowing again. |
| 02:09.2 | Support at 100,000 orders | History loads 25 orders per page. For a 500-order customer, the first page took 5.46 ms at p95 locally. |

## Check the recording

- **Support.** Search by courier reference `DL883201` to see why the matched shipment and latest order differ. Open T501 to edit the proposed reply. Copying the text leaves sending to the agent.
- **Benchmark.** The [saved comparison](../results/runs/20261213T084927Z-1fca9f/comparison.json) includes token counts, timings, pricing and the cost formula. The [Analytics screenshot](screenshots/analytics-desktop.png) shows the same run. Green highlights in the recording draw attention to the row under discussion.
- **Quality.** The [AI review](../eval/reviews/20261213T084927Z-1fca9f.md) gives 10/15 and 14/15. The coupon example quotes both saved replies. Compare them with [question 7](../eval/expected.md). The Analytics quality field is reserved for the candidate’s own review.
- **AI coding mistake.** The original badge forced a single line. GitHub Actions exposed a failure missed by local fonts. The recording replays that style on the same 320 px viewport with DejaVu Sans, then shows the corrected component. Page width changes from 323 to 320 px. The [automated check](../frontend/e2e/responsive.spec.ts) covers both the dashboard and order detail.
- **Scale.** The [100,000-order benchmark](evidence/after/bench_100k_paged.json) measures the first 25 orders through the local in-process HTTP endpoint. Its latency is separate from provider response time.
