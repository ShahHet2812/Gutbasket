# Daily Brew narrated walkthrough

[Play or download the MP4](https://raw.githubusercontent.com/ShahHet2812/Gutbasket/main/docs/Daily-Brew-Walkthrough.mp4) · [Repository copy](Daily-Brew-Walkthrough.mp4) · [English subtitles](Daily-Brew-Walkthrough.en.srt)

**4:42 · 1080p · English AI narration · On-screen captions · 14 chapters**

Asha has four orders and two open tickets. The demo follows her request through the support console, then shows how Brew Buddy decides when to hand an order question to a person.

The demo uses fictional orders and offline chat. At **2:54**, Analytics shows the [saved Gemini 3.1 Flash-Lite run](../results/runs/20261213T084927Z-1fca9f/manifest.json). Costs use paid list prices for comparison. The run used the Free tier. Human grades are pending, and the Dubai segment describes a proposed extension.

## Find a scene

| Start | What to look for |
| --- | --- |
| 0:00 | Asha’s request, the two exception flags and a confirmed delay |
| 0:25 | Phone, order ID and courier searches, newest-first history and missing dispatch dates |
| 0:53 | Editable ticket replies, draft persistence and four order statuses |
| 1:28 | Indexed lookups on 100,000 orders |
| 1:45 | Brew Buddy retrieval, source details, caching and fixed replies |
| 2:39 | The 15-question test set and expected answers |
| 2:54 | Gemini results table, latency and estimated cost per 1,000 questions |
| 3:45 | AI review, a missed coupon detail and the proposed Dubai rollout |
| 4:11 | Reproducing the 320 px layout failure and testing the fix |

## Transcript

### 0:00 · Daily Brew

| Start | Screen | Narration |
| --- | --- | --- |
| 0:00 | Support console and Brew Buddy | “Where’s my order?” Asha has four orders and two open tickets. Which shipment does she mean? |

### 0:05 · Support dashboard

| Start | Screen | Narration |
| --- | --- | --- |
| 0:05 | Exception dashboard | This is Daily Brew. The dashboard turns a thousand fictional orders into a short list of cases that need attention. |
| 0:13 | Two flags | On the left are late shipments. On the right are customers with more than one open ticket. |
| 0:19 | Confirmed delay | Open the first shipment. It left the warehouse over seven days ago, and there’s still no delivery confirmation. |

### 0:25 · Search by phone, order ID and AWB

| Start | Screen | Narration |
| --- | --- | --- |
| 0:25 | Phone number | Now let’s find Asha by phone. Her full history appears newest first. The latest order is packed. |
| 0:32 | Order ID | Searching by order ID highlights an earlier shipment. Both orders stay visible, so the agent can tell them apart. |
| 0:39 | Courier tracking number · AWB | The courier’s tracking number finds that same shipment. Its order date is known, but its dispatch date is missing. |
| 0:46 | Estimated delay | The warning asks the agent to verify dispatch. Counting this as a confirmed delay would inflate the queue. |

### 0:53 · Tickets, drafts and status replies

| Start | Screen | Narration |
| --- | --- | --- |
| 0:53 | Repeat contact | Here’s Asha’s original message. She followed up the next morning, so the badge shows two open tickets. |
| 1:00 | Status-based reply | For each open ticket, the console suggests a reply based on the latest order. This one explains the packed status. |
| 1:07 | Edit the draft | But which order did she mean? Let’s edit the reply to ask before giving her the wrong update. |
| 1:13 | Reload and copy | The draft survives a reload. Copy puts it on the clipboard, leaving the agent in control of sending. |
| 1:19 | Three more status templates | Shipped replies include tracking when available. Delivered replies cover missing parcels, and returned orders get a different next step. |

### 1:28 · 100,000-order benchmark

| Start | Screen | Narration |
| --- | --- | --- |
| 1:28 | 100,000 orders | At one lakh orders, a database index keeps each customer’s orders together, sorted by date and order ID. |
| 1:36 | First page of 25 | Even for a customer with 500 orders, the first 25 took under six milliseconds at the ninety-fifth percentile locally. |

### 1:45 · Brew Buddy and retrieval

| Start | Screen | Narration |
| --- | --- | --- |
| 1:45 | Knowledge base | Brew Buddy starts with five supplied knowledge entries and fifteen new ones. The baseline sends all twenty for every question. |
| 1:53 | Ask a brewing question | Let’s ask how to make cold brew. The offline demo shows the matching recipe, including the one-to-eight ratio and steeping time. |
| 2:01 | Inspect sources · BM25 | Open the explanation. BM25 ranks the passages by relevance, so we only need to send the top matches. |
| 2:09 | Reuse a safe answer | Ask the same question again. The cached answer avoids another model call. We disable caching for the benchmark. |

### 2:16 · Fixed replies and handover

| Start | Screen | Narration |
| --- | --- | --- |
| 2:16 | Medical referral | A pregnancy question takes a different route. A fixed reply refers the customer to a doctor without calling the model. |
| 2:24 | Order handover | Now ask, “Where’s my order?” Brew Buddy asks for the order number and hands over to support, without guessing a delivery date. |
| 2:32 | Outside the knowledge base | A cricket question is outside the knowledge base. The assistant acknowledges the gap and offers a handover. |

### 2:39 · Questions and rubric

| Start | Screen | Narration |
| --- | --- | --- |
| 2:39 | 15 paired questions | The fifteen test questions include Hinglish, an angry complaint and a café question the knowledge base can’t answer. |
| 2:46 | Expected answers | Each question has a rubric. For storage, the answer needs both the seven-day limit and the correct fridge temperature. |

### 2:54 · Gemini results

| Start | Screen | Narration |
| --- | --- | --- |
| 2:54 | Analytics · Free tier | Here are the saved Gemini 3.1 Flash-Lite results. We measured real requests separately from the offline demo. |
| 3:02 | 15 calls versus 9 | The baseline called Gemini fifteen times. Six fixed replies brought that down to nine, with no retries or failures. |
| 3:10 | Average tokens per question | Average input dropped from about 2,784 tokens to 319. Output fell from 52 to 26. |
| 3:19 | Average response time | Average latency fell from 4.4 seconds to about one. One slow baseline response took 17 seconds. |

### 3:27 · Estimated cost

| Start | Screen | Narration |
| --- | --- | --- |
| 3:27 | Estimated rupees per 1,000 questions | At paid rates, a thousand questions would cost about 72 rupees versus 11. The benchmark itself ran on the free tier. |
| 3:36 | How the estimate works | We priced input and output separately, converted to rupees, then averaged across all fifteen questions, including the six local replies. |

### 3:45 · AI grading and coupon example

| Start | Screen | Narration |
| --- | --- | --- |
| 3:45 | AI review · Human grades pending | Codex rated 10 baseline answers and 14 optimised answers good. This is an AI review. Human grading is still pending. |
| 3:54 | Question 7 · A shared mistake | Both answers correctly say offers can’t be combined. Both miss a required detail. First Brew gives ten percent off the first order. |

### 4:03 · Dubai proposal

| Start | Screen | Narration |
| --- | --- | --- |
| 4:03 | Dubai · Proposed rollout | For Dubai, the proposed design shares brewing facts, but filters delivery rules and prices by market before searching. |

### 4:11 · AI coding mistake and fix

| Start | Screen | Narration |
| --- | --- | --- |
| 4:11 | The bug that local tests missed | The coding assistant made a subtle mistake here. It forced the shipment badge onto one line. Local tests passed. |
| 4:18 | Reproducing the overflow | GitHub Actions caught it. With a wider font, the page exceeded the 320-pixel screen by three pixels. |
| 4:26 | Fix and regression test | The fix lets the badge wrap. A browser test now checks both the dashboard and order detail, including the badge’s own width. |

### 4:34 · Back to the customer

| Start | Screen | Narration |
| --- | --- | --- |
| 4:34 | Back to the customer | Back to Asha. Brew Buddy knows when to hand over, and now the agent can ask which shipment she means. |

## Check the recording

- **Support.** Search by courier reference `DL883201` to see why the matched shipment and latest order differ. Open T501 to edit the proposed reply. Copying the text leaves sending to the agent.
- **Benchmark.** The [saved comparison](../results/runs/20261213T084927Z-1fca9f/comparison.json) includes token counts, timings, pricing and the cost formula. The [Analytics screenshot](screenshots/analytics-desktop.png) shows the same run. Green highlights in the recording draw attention to the row under discussion.
- **Quality.** The [AI review](../eval/reviews/20261213T084927Z-1fca9f.md) gives 10/15 and 14/15. The coupon example quotes both saved replies. Compare them with [question 7](../eval/expected.md). The Analytics quality field is reserved for the candidate’s own review.
- **AI coding mistake.** The original badge forced a single line. GitHub Actions exposed a failure missed by local fonts. The recording replays that style on the same 320 px viewport with DejaVu Sans, then shows the corrected component. Page width changes from 323 to 320 px. The [automated check](../frontend/e2e/responsive.spec.ts) covers both the dashboard and order detail.
- **Scale.** The [100,000-order benchmark](evidence/after/bench_100k_paged.json) measures the first 25 orders through the local in-process HTTP endpoint. Its latency is separate from provider response time.
