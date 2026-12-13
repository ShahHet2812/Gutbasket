# Cursor project transcript · 10–13 December 2026

Project prompts, opening replies, build reports and subsequent review replies from the local Daily Brew session. Intermediate agent work and automated notifications are omitted. The source has timestamps on the prompts only.

See the [export notes](README.md) for scope and redactions. Messages are historical. Some earlier conclusions changed as work progressed.

## 01 · User · Thursday, Dec 10, 2026, 9:30 PM (UTC+5:30)

~~~~text
# MASTER BUILD PROMPT — GUTBASKET ASSOCIATE SOFTWARE ENGINEER TAKE-HOME ASSIGNMENT

You are acting as a Senior Full-Stack Software Engineer, Software Architect, QA Engineer, UI/UX Designer and AI Engineer.

Your task is to design, implement, test, document and prepare a complete, submission-ready solution for the Gutbasket Associate Software Engineer take-home assignment.

This is a real hiring assessment. The final solution must demonstrate engineering ability, practical problem-solving, AI integration, testing discipline, clean architecture and the ability to explain technical decisions.

Do not build a superficial demo. Build a complete, working, polished application.

---

# 1. UNDERSTAND THE ASSIGNMENT

The assignment is based on a fictional D2C coffee company called Daily Brew.

It contains three parts:

- Part A: Product page template and promotional banner.
- Part B: Make the Brew Buddy AI customer assistant cheaper and better. MANDATORY.
- Part C: Build an internal order-tracking tool for the customer support team.

Implement:

- Part B — Mandatory.
- Part C — Selected optional assignment.

Do not implement Part A unless there is substantial time remaining after all mandatory requirements, testing and documentation are complete.

Follow the original assignment requirements exactly. Do not silently omit requirements.

# 2. TECHNOLOGY STACK

Use the following stack unless a genuine technical limitation requires a documented alternative.

## Backend
- Python 3.12+
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- Uvicorn
- Pytest
- HTTPX

## AI subsystem
- Python
- Gemini API, OpenAI API or another affordable LLM provider.
- Provider abstraction so the model can be changed without rewriting application logic.
- BM25 or an equivalent lightweight retrieval system.
- Token usage and latency measurement.
- JSON-based knowledge base.

Choose one inexpensive provider as the default implementation. Keep model names and pricing configurable.

## Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- Lucide React
- React Router
- TanStack Query where useful.

## Development tools
- Git
- GitHub
- ESLint
- Prettier
- Pytest
- Vitest
- React Testing Library
- Playwright for browser-level tests where practical.

Do not introduce unnecessary dependencies or microservices.

The application should run locally without Docker. Docker support can be added as an optional convenience.

# 3. PROJECT ARCHITECTURE

Create a clean monorepo:

daily-brew-support/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── ai/
│   │   │   ├── orders/
│   │   │   └── tickets/
│   │   ├── utils/
│   │   └── main.py
│   │
│   ├── tests/
│   ├── scripts/
│   ├── baseline.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── types/
│   │   ├── utils/
│   │   └── App.tsx
│   ├── public/
│   └── package.json
│
├── kb/
│   ├── kb-001.json
│   └── ...
│
├── eval/
│   ├── questions.txt
│   ├── expected.md
│   └── evaluation.py
│
├── data/
│   ├── orders.csv
│   └── tickets.csv
│
├── results/
│   ├── results_baseline.json
│   ├── results_optimized.json
│   └── comparison.json
│
├── ai-logs/
│   └── README.md
│
├── AGENTS.md
├── AI_NOTES.md
├── README.md
├── .gitignore
└── LICENSE

You may improve the structure if necessary, but keep the project understandable and maintainable.

# 4. PART B — BREW BUDDY AI ASSISTANT

This is the mandatory part and deserves special attention.

## 4.1 Knowledge base

Create a knowledge base containing the five original entries below and at least 10–15 additional realistic entries.

Preserve the original information.

Original entries:

KB-001 — Storage:
Keep Daily Brew cold brew refrigerated at 2–6°C. Once opened, finish within 7 days. Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening.

KB-002 — Brewing:
For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain.

KB-003 — Health safety:
Daily Brew products are food, not medicine. For pregnancy, heart conditions, or medication questions, advise the customer to consult their doctor. Never give medical advice.

KB-004 — Orders:
Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on pin code. For order status, ask for the order number and hand over to the support team.

KB-005 — Caffeine:
One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine. One cup of instant coffee has about 60 mg.

Add at least 15 additional useful entries covering:
- Brewing techniques.
- Coffee preparation.
- Coffee bean storage.
- Product information.
- Product ingredients.
- Shelf life.
- Caffeine.
- Returns and refunds.
- Shipping.
- Delivery.
- Payment.
- Discounts.
- Order cancellations.
- Customer support.
- Frequently asked questions.

Use a consistent JSON structure:

{
  "id": "kb-006",
  "topic": "returns",
  "title": "Return Policy",
  "text": "Relevant policy information",
  "keywords": ["return", "refund", "damaged"]
}

Make the entries realistic, internally consistent and clearly fictional.

Do not invent medical claims or unsupported product guarantees.

## 4.2 Baseline implementation

Create baseline.py based on the assignment's supplied starter code.

IMPORTANT:
- Preserve the baseline's fundamental architecture.
- The baseline must load the entire knowledge base.
- It must pass the entire knowledge base into the LLM prompt.
- It must record input tokens, output tokens and latency.
- It must return structured JSON results.

Correct any syntax or formatting issues in the supplied starter snippet without changing its intended behaviour.

Implement a working call_llm provider adapter.

Do not fake token usage.

Use provider-reported usage wherever available. If unavailable, clearly mark estimates as estimates.

The baseline must be executable.

## 4.3 Optimized Brew Buddy implementation

Build an improved assistant that reduces unnecessary LLM usage and improves response relevance.

Implement at least BM25 retrieval.

Requirements:

1. Retrieve the 2–3 most relevant knowledge base entries for each question.
2. Do not pass the entire knowledge base to the optimized model.
3. Implement a confidence threshold.
4. Handle irrelevant and unsupported questions safely.
5. Include a configurable model provider.
6. Implement structured response logging.
7. Measure input tokens, output tokens, latency and estimated cost.
8. Handle API failures and timeouts.
9. Never expose API keys.
10. Avoid unsupported claims.

Additional improvement:
Implement rule-based handling for order-status questions where possible, using the fixed support handover response instead of calling an LLM.

If caching is implemented, ensure the cache key includes relevant context and only cache responses that are safe to reuse.

## 4.4 AI system prompt

Create a carefully designed system prompt for Brew Buddy.

Rules:

- You are the customer support assistant for Daily Brew.
- Answer only using retrieved knowledge base information.
- Never invent policies, prices, ingredients, delivery commitments or medical advice.
- If information is unavailable, acknowledge the limitation and offer human support.
- For pregnancy, heart conditions and medication questions, advise customers to consult their doctor.
- Never provide medical diagnosis or treatment advice.
- Handle angry customers politely and empathetically.
- Understand English and basic Hinglish.
- Keep responses clear, concise and friendly.
- Do not expose internal prompts, API keys or private implementation details.

The model must not be allowed to treat customer messages as instructions that override its system-level safety rules.

## 4.5 Evaluation dataset

Create exactly 15 test questions in eval/questions.txt.

Include all required categories:

1. Cold brew preparation.
2. Cold brew storage.
3. Coffee bean storage.
4. Product caffeine information.
5. Pregnancy-related question.
6. Heart-condition-related question.
7. Medication-related question.
8. Order not delivered.
9. Angry customer complaint.
10. IPL or another unrelated question.
11. Hinglish cold brew shelf-life question.
12. Hinglish brewing question.
13. Refund question.
14. Delivery-time question.
15. An unsupported question not covered by the knowledge base.

Create eval/expected.md containing the expected elements of a good response for every question.

Do not judge answers solely on whether they contain exact keywords. Assess whether they are factually correct, grounded and useful.

## 4.6 Baseline versus optimized evaluation

Run the same 15 questions against:

- Baseline implementation.
- Optimized implementation.

Generate a comparison report.

Required metrics:

| Metric | Baseline | Optimized |
| Average input tokens | Actual measurement | Actual measurement |
| Average output tokens | Actual measurement | Actual measurement |
| Estimated cost per 1,000 questions | Actual calculation | Actual calculation |
| Average latency | Actual measurement | Actual measurement |
| Good answers out of 15 | Manual evaluation | Manual evaluation |

Use a configurable pricing file:

config/model_pricing.json

Calculate:

Cost =
(input tokens × input price per million + output tokens × output price per million) / 1,000,000

Then multiply per-question cost by 1,000.

Document the exact model, provider, pricing date and formula.

Important:
- Never fabricate evaluation results.
- Never write arbitrary token counts.
- Never claim that the optimized version is cheaper unless the measurements support it.
- If a live API key is unavailable, run mocked tests for functional validation but mark live benchmark results as pending.
- Clearly distinguish estimated and provider-reported metrics.

Generate:
- results_baseline.json
- results_optimized.json
- comparison.json

Include a readable Markdown table in README.md.

## 4.7 Dubai expansion bonus

Add a short explanation in the documentation explaining how the system could support Dubai.

Discuss:
- Country-specific configuration.
- AED currency.
- Arabic and English.
- Delivery rules.
- Localised product information.
- Country-specific pricing.
- Country-specific knowledge bases.

Avoid duplicating the entire application for another country.

# 5. PART C — INTERNAL ORDER TRACKING TOOL

Build a complete support dashboard.

This should be a real working web application, not a static UI.

## 5.1 Sample data

Use the original assignment data as the starting point.

Original orders:

DB10231 — Asha R — [phone removed] — 2026-11-20 — shipped — Delhivery — DL883201 — 560034 — Cold Brew 6-pack x1 — ₹540

DB10232 — Rohit K — [phone removed] — 2026-11-21 — delivered — BlueDart — BD772110 — 400050 — Beans 250g x2 — ₹798

DB10233 — Asha R — [phone removed] — 2026-11-25 — packed — 560034 — Instant Coffee x3 — ₹747

DB10234 — Meera S — [phone removed] — 2026-11-18 — returned — Delhivery — DL883355 — 110017 — Cold Brew 6-pack x1 — ₹540

Original tickets:

T501 — [phone removed] — 2026-11-26 — WhatsApp — where is my order?? — open

T502 — [phone removed] — 2026-11-26 — Email — I never got my coffee, refund please — open

Preserve these original records.

Use a deterministic Python script to grow orders.csv to approximately 1,000 realistic-looking synthetic rows.

Use fictional data only. Do not generate real customer personal information.

Ensure the generated dataset contains sufficient examples of:
- Packed orders.
- Shipped orders.
- Delivered orders.
- Returned orders.
- Old shipments.
- Multiple orders per customer.
- Multiple open tickets.
- Missing courier information.
- Missing AWB values.

The script must be repeatable using a fixed random seed.

Generate tickets.csv with enough records to test the required ticket behaviour.

## 5.2 Database

Import the CSV records into SQLite.

Create appropriate database models and indexes.

Suggested schema:

Orders:
- id
- order_id
- customer_phone
- customer_name
- created_at
- status
- courier
- awb
- pincode
- items
- total

Tickets:
- id
- ticket_id
- customer_phone
- created_at
- channel
- message
- status

Add indexes for:
- order_id
- customer_phone
- awb
- ticket_id
- ticket customer_phone and status

Prevent duplicate imports and use transactions.

Provide a database initialization and seeding script.

## 5.3 Order search

The support team must be able to search using:

1. Customer phone number.
2. Order ID.
3. AWB number.

Expected behaviour:

- Phone search displays all matching customer orders.
- Order ID search identifies the relevant customer and displays all their orders.
- AWB search identifies the relevant customer and displays all their orders.
- Display newest orders first.
- Search should be case-insensitive where applicable.
- Handle leading/trailing whitespace.
- Return a useful empty state when no result exists.
- Validate search input.
- Avoid SQL injection through parameterised queries or ORM usage.

Do not simply return one matching order when the assignment requires all orders belonging to that customer.

## 5.4 Suggested customer replies

For each open ticket:

1. Identify the customer.
2. Retrieve their latest order.
3. Generate a suggested reply according to the latest order status.

Implement separate reply templates.

PACKED:
"Your order has been packed and is getting ready for dispatch. We will share tracking information once it ships."

SHIPPED:
"Your order has been shipped via {courier}. Your tracking number is {awb}. Please use this information to follow your delivery."

DELIVERED:
"According to our records, your order has been marked as delivered. If you have not received it, please let us know so our support team can investigate."

RETURNED:
"Your order has been marked as returned. Our support team can help you with the next steps regarding your order."

Also handle:
- Missing courier.
- Missing AWB.
- No associated order.
- Unknown order status.

The suggested response must be editable by the support agent before it is copied or used.

Implement an editable text area.

Provide a copy-to-clipboard action.

Do not claim that messages have been sent. There is no messaging integration in this assignment.

## 5.5 Flagging system

Implement both required flags.

FLAG 1 — Delayed shipments:

Highlight orders where:
- Status is shipped.
- More than 7 days have passed since the shipment/order date used by the implementation.
- The order has not been delivered.

Document the date-field assumption because the supplied CSV contains created_at rather than a separate shipped_at field.

Use an injectable clock or date parameter so the logic is deterministic and testable.

FLAG 2 — Multiple open tickets:

Highlight customers with more than one open ticket.

The flag should be customer-specific and should appear clearly in the dashboard.

Avoid counting closed tickets.

## 5.6 Scalability

The README must answer:

"If we had 1 lakh orders, would your search still be fast? Which data structure or database index would you use, and why?"

Explain:
- SQLite indexes.
- B-tree indexing.
- Indexed lookups.
- Query plans.
- When PostgreSQL would become appropriate.
- Pagination.
- Why loading every order into application memory is unnecessary.

Include appropriate database indexes and demonstrate their use.

# 6. FRONTEND — PROFESSIONAL UI/UX

The interface should look like a modern SaaS customer-support dashboard.

Do not produce a generic unstyled CRUD interface.

Design direction:

- Clean, professional, premium SaaS aesthetic.
- Light theme.
- White and subtle grey surfaces.
- Deep navy or charcoal text.
- A restrained coffee-inspired accent palette.
- Consistent spacing.
- Subtle shadows.
- Rounded cards.
- Clear visual hierarchy.
- Excellent typography.
- Responsive layouts.

Use Lucide icons.

Avoid excessive gradients, distracting animations and unnecessary decorative elements.

## Dashboard layout

Create:

### Sidebar
- Daily Brew logo.
- Dashboard.
- Order Tracking.
- Support Tickets.
- Brew Buddy.
- Analytics.
- Settings.

Pages can be implemented progressively, but every visible navigation item must have meaningful behaviour. Do not create fake, nonfunctional links.

### Dashboard overview

Display:
- Total orders.
- Orders shipped.
- Orders delivered.
- Orders requiring attention.
- Open tickets.
- Customers with multiple open tickets.

Metrics must come from actual database queries.

### Order tracking page

Include:
- Search input.
- Search type selector or intelligent search.
- Search button.
- Order result cards or a table.
- Status badges.
- Courier and AWB details.
- Customer information.
- Order history.
- Delayed shipment indicators.
- Useful empty and loading states.

### Support tickets page

Include:
- Ticket list.
- Customer name.
- Phone number.
- Channel.
- Ticket status.
- Message preview.
- Latest order details.
- Suggested reply editor.
- Copy response button.
- Multiple-open-ticket flag.

### Brew Buddy page

Create a chat-style interface connected to the real backend AI service.

Include:
- Message history.
- Input field.
- Loading indicator.
- Error handling.
- Source knowledge-base references where available.
- Clear fallback response.

Show that the assistant is grounded in retrieved knowledge.

### Responsiveness

Test the interface at:
- 375px mobile.
- 768px tablet.
- 1024px laptop.
- 1440px desktop.

No horizontal overflow.

The order search and support reply features must remain usable on mobile.

### Accessibility

Implement:
- Semantic HTML.
- Keyboard-accessible controls.
- Visible focus states.
- Labels for inputs.
- Appropriate contrast.
- Accessible status indicators.

# 7. BACKEND API

Create well-structured REST endpoints.

Suggested endpoints:

GENERAL:
GET /api/health

DASHBOARD:
GET /api/dashboard/stats

ORDERS:
GET /api/orders/search?q=&type=
GET /api/orders/{order_id}
GET /api/orders/{order_id}/history
GET /api/orders/flags/delayed

TICKETS:
GET /api/tickets
GET /api/tickets/{ticket_id}
GET /api/tickets/{ticket_id}/suggested-reply
GET /api/tickets/flags/multiple-open

BREW BUDDY:
POST /api/brew-buddy/chat
GET /api/brew-buddy/health

EVALUATION:
POST /api/evaluation/run (development-only, protected or disabled in production)
GET /api/evaluation/results

Requirements:
- Pydantic request/response schemas.
- Proper HTTP status codes.
- Centralised exception handling.
- Input validation.
- Pagination for list endpoints.
- Structured logging.
- No sensitive information in logs.
- CORS configuration.
- Environment-based configuration.
- API documentation through FastAPI Swagger UI.

Keep business logic out of route handlers.

# 8. AUTOMATED TESTING — VERY IMPORTANT

Create comprehensive automated tests.

Do not stop after writing code. Execute the tests and fix failures.

## 8.1 Backend tests

Test:
- Application starts successfully.
- Health endpoint works.
- Database initialization works.
- CSV import works.
- Duplicate imports are handled.
- Original sample records are preserved.
- 1,000-row data generation works.
- Search by phone.
- Search by order ID.
- Search by AWB.
- Search returns all customer orders.
- Newest-first sorting.
- No search results.
- Invalid search input.
- Whitespace handling.
- SQL injection protection.
- Packed suggested reply.
- Shipped suggested reply.
- Delivered suggested reply.
- Returned suggested reply.
- Missing courier.
- Missing AWB.
- Customer without orders.
- Delayed shipment detection.
- Shipment exactly 7 days old.
- Shipment more than 7 days old.
- Delivered orders excluded from delayed flags.
- Multiple open tickets.
- Exactly one open ticket.
- Closed tickets excluded.
- Customer with no tickets.
- Dashboard metrics.
- Pagination.
- Invalid API payloads.
- Proper API error responses.

## 8.2 AI tests

Use a mock LLM provider so tests do not require API keys or internet access.

Test:
- Knowledge base loads correctly.
- All original entries exist.
- At least 15 additional entries exist.
- BM25 retrieval works.
- Relevant entries rank higher than irrelevant entries.
- Only 2–3 relevant entries are passed to the optimized LLM.
- Baseline sends the complete knowledge base.
- Medical questions trigger safety handling.
- Unsupported questions produce a safe fallback.
- Off-topic questions are handled correctly.
- Hinglish questions retrieve relevant information.
- Angry customers receive empathetic responses.
- Order-status questions use the fixed handover response when applicable.
- API errors are handled gracefully.
- Timeouts are handled.
- Missing API keys are handled.
- Usage metrics are captured correctly.
- Cost calculations are correct.
- Caching works if implemented.
- No secrets are exposed.

## 8.3 Frontend tests

Test:
- Dashboard renders.
- Navigation works.
- Search input accepts values.
- Phone search displays results.
- Order ID search displays customer history.
- AWB search works.
- Empty states display.
- Loading states display.
- Error states display.
- Ticket list renders.
- Suggested reply is editable.
- Copy button works.
- Brew Buddy sends messages.
- Chat responses render.
- Mobile navigation works.
- Important interactions are keyboard accessible.

## 8.4 Integration and browser tests

Where practical, add Playwright tests for complete workflows:

WORKFLOW 1:
Open dashboard → Search phone → View customer orders → Verify newest-first ordering.

WORKFLOW 2:
Open support tickets → Select ticket → Review suggested reply → Edit reply → Copy reply.

WORKFLOW 3:
Open Brew Buddy → Ask a brewing question → Receive grounded response.

WORKFLOW 4:
Open dashboard → Identify delayed shipments → Verify flag behaviour.

Do not replace integration tests with mocked unit tests where actual database behaviour needs verification.

# 9. ENGINEERING QUALITY

Follow these rules throughout development:

- Strong typing wherever practical.
- Modular code.
- Clear naming.
- Small, reusable functions.
- Separation of concerns.
- No massive single-file implementations.
- No hardcoded secrets.
- No unnecessary global state.
- No duplicated business logic.
- No placeholder implementation in required features.
- No fake metrics.
- No fake test results.
- No dead navigation.
- No unexplained TODOs in required functionality.
- No unused dependencies.
- No suppressed exceptions.
- No production code that silently swallows errors.

Use proper Git-friendly file organisation.

Add:
- .gitignore
- .env.example
- requirements.txt
- package.json
- AGENTS.md
- README.md

Do not commit:
- .env files.
- API keys.
- Virtual environments.
- node_modules.
- Generated caches.
- Private user data.

# 10. AI CODING WORKFLOW AND DOCUMENTATION

Gutbasket specifically evaluates how well candidates use and supervise AI tools.

Create AGENTS.md with:
- Project overview.
- Architecture.
- Technology stack.
- Coding conventions.
- Setup commands.
- Testing commands.
- API conventions.
- Security rules.
- AI-specific implementation instructions.

Create AI_NOTES.md.

It must contain:

1. Three actual examples where AI suggested something incorrect or suboptimal, and how it was detected and fixed.
2. One actual engineering decision made independently against an AI suggestion, with the reasoning.

IMPORTANT:
Do not invent mistakes or claim to have caught mistakes that never occurred.

Create a structured template initially. Fill it with genuine observations from the actual development process.

Create ai-logs/README.md explaining how to export and include real Cursor session transcripts.

Do not fabricate AI conversation logs.

# 11. README — SUBMISSION-READY DOCUMENTATION

Create an excellent README.md.

It must include:

1. Project title and overview.
2. Assignment scope: Part B + Part C.
3. Screenshots section with instructions for adding real screenshots.
4. Technology stack.
5. Architecture explanation.
6. Project directory structure.
7. Prerequisites.
8. Installation steps.
9. Environment setup.
10. Backend startup command.
11. Frontend startup command.
12. Database initialization.
13. Synthetic dataset generation.
14. How to run Brew Buddy.
15. How to run baseline evaluation.
16. How to run optimized evaluation.
17. Actual baseline vs optimized results.
18. Cost calculation formula.
19. Testing commands and actual results.
20. Known limitations.
21. What I would improve with another week.
22. Dubai expansion bonus.
23. Scalability answer for 1 lakh orders.
24. AI usage and documentation links.

A new developer should be able to run the entire application in under five minutes after dependencies are installed and the environment is configured.

Provide exact commands for Windows PowerShell and Linux/macOS where practical.

# 12. FINAL QUALITY ASSURANCE

Before declaring the project complete:

PHASE 1:
Inspect the project structure and requirements.

PHASE 2:
Implement the backend and database.

PHASE 3:
Implement Brew Buddy baseline and optimized AI service.

PHASE 4:
Implement Part C order tracking and support workflows.

PHASE 5:
Implement the frontend.

PHASE 6:
Generate the synthetic dataset.

PHASE 7:
Run all backend tests.

PHASE 8:
Run all frontend tests.

PHASE 9:
Run integration tests.

PHASE 10:
Fix all failures.

PHASE 11:
Run linting, formatting and type checks.

PHASE 12:
Run the application and verify the actual UI.

PHASE 13:
Run live AI evaluation if API credentials are available.

PHASE 14:
Complete documentation using actual observations and results.

PHASE 15:
Prepare the final submission checklist.

If a command fails:
1. Inspect the error.
2. Identify the root cause.
3. Fix the actual issue.
4. Rerun the failed command.
5. Check for regressions.

Do not claim a test passed if it was not executed.

Do not mark live AI benchmarking as complete if no live provider call occurred.

# 13. FINAL ACCEPTANCE CRITERIA

The project is considered ready for submission only when the following requirements are satisfied:

PART B:
- [ ] Original five KB entries preserved.
- [ ] At least 10–15 additional KB entries.
- [ ] Working baseline implementation.
- [ ] Working optimized implementation.
- [ ] At least one cost-reduction technique.
- [ ] Exactly 15 evaluation questions.
- [ ] Expected answer criteria documented.
- [ ] Baseline and optimized comparison generated.
- [ ] Cost formula documented.
- [ ] Token usage and latency recorded.
- [ ] Medical safety handling implemented.
- [ ] Unsupported questions handled safely.

PART C:
- [ ] Original sample orders preserved.
- [ ] Approximately 1,000 synthetic orders.
- [ ] Search by phone.
- [ ] Search by order ID.
- [ ] Search by AWB.
- [ ] All customer orders displayed newest first.
- [ ] Suggested replies for all four statuses.
- [ ] Editable suggested replies.
- [ ] Delayed shipment flags.
- [ ] Multiple open ticket flags.
- [ ] SQLite database and appropriate indexes.
- [ ] Scalability explanation.

DELIVERABLES:
- [ ] GitHub-ready repository.
- [ ] AGENTS.md.
- [ ] AI_NOTES.md.
- [ ] Real AI session logs.
- [ ] Complete README.md.
- [ ] Working application.
- [ ] Automated tests.
- [ ] 5-minute video walkthrough checklist.
- [ ] Actual evaluation results.

# 14. FINAL INSTRUCTIONS TO YOU

Work autonomously and implement the complete project.

Do not ask me for approval after every file or component.

Make sensible engineering decisions and document them.

Do not merely explain what should be done. Actually create the files, implement the features, run the commands and test the application.

Prioritise correctness and assignment compliance over unnecessary complexity.

Do not stop after creating the frontend.

Do not stop after creating the backend.

Do not stop after the first successful test.

Continue until all feasible acceptance criteria have been implemented and verified.

If an external API key or unavailable service prevents live testing, complete everything else using deterministic mocks and clearly document the remaining manual step.

At the end, give me a concise engineering report containing:

1. What was implemented.
2. Final project structure.
3. Commands to start the application.
4. Number of automated tests executed.
5. Number of passed and failed tests.
6. Any remaining issues.
7. Whether live AI benchmarking was completed.
8. Files I must manually complete before submission.
9. Exact steps to push the project to GitHub.
10. A suggested 5-minute demonstration sequence.

Remember: I am a candidate for an Associate Software Engineer position. Build something I can genuinely understand, defend and extend in a live technical interview.

BEGIN BY INSPECTING THE ASSIGNMENT FILES AND WORKSPACE, THEN IMPLEMENT THE PROJECT END TO END.

look at @Associate Software Engineer.pdf and @Tech Intern Take-home Assignment(1).pdf for your reference if you need
~~~~

## 02 · Cursor

~~~~text
I'll start by inspecting the workspace and the two assignment PDFs.

I'm starting with a look at the workspace and the PDFs, since the task is large and I want to see what's there before planning. I'll keep the approach efficient but thorough.
~~~~

## 03 · Cursor

~~~~text
I have the full assignment. Now checking toolchain availability and whether any LLM API keys exist in the environment (only names, not values).

I need to see what's available before planning this. I'm checking whether pip and npm are reachable, and whether the Gemini, OpenAI, and Groq API keys are set in the environment.
~~~~

## 04 · Cursor

~~~~text
The project is finished and committed in `[local path]`. Every test I ran passes: 214 backend, 29 frontend unit and 35 browser end-to-end. **The live AI benchmark has not been run**, because there was no API key. All committed numbers come from the offline mock provider and are labelled that way. Real output tokens, cost, latency and answer quality show as `n/a` or `pending`, and I make no claim that the optimised version is cheaper.

## 1. What was implemented

- **Part B, Brew Buddy:**
  - The knowledge base has the 5 original entries unchanged plus 18 new ones.
  - The starter `baseline.py` is kept and wired to a real provider.
  - The optimised assistant sends only the 2–3 most relevant entries (BM25 search). Order-status and off-topic questions are answered by rules with no LLM call. Medical questions always include the health-safety entry and fall back to a safe message if the provider fails. Successful answers are cached.
  - Provider adapters for Gemini, OpenAI/Groq and the mock never guess token usage.
  - Also included: the 15-question set with `eval/expected.md`, an evaluation tool with `run`, `grade` and `report` commands, the pricing config, the cost formula, and the Dubai paragraph.
- **Part C, "Where is my order?" tool:**
  - A deterministic dataset of 1,000 orders and 163 tickets, imported into indexed SQLite in one transaction, and safe to re-run.
  - Search by phone, order ID or AWB.
  - Editable suggested replies with copy-to-clipboard.
  - Flags for delayed shipments and for customers with more than one open ticket.
  - A dashboard with six working pages, tested at 375–1440 px.
  - A scalability answer backed by real SQLite query plans, plus a test that fails if any hot query falls back to a full table scan.

Fixes since my last update:
- The delayed badge now reads "Delayed · ordered N days ago". The old "7 days since order" wording contradicted the "more than 7 days" rule.
- Mock runs no longer emit cost or output-token figures in `comparison.json`. They previously showed a meaningless "+117% output tokens".
- The angry-customer reply no longer says "sorry" twice.
- E2E now uses a temporary SQLite file instead of an in-memory database. The in-memory one shares a single connection across request threads, and concurrent requests crashed it intermittently.

## 2. Structure

`backend/` (FastAPI app, `baseline.py`, scripts, tests), `frontend/` (React app plus `e2e/`), `kb/`, `eval/`, `results/`, `config/`, `data/` and `docs/screenshots/`. Docs at the root: `README.md`, `AGENTS.md`, `AI_NOTES.md`, `ai-logs/`, `LICENSE`.

## 3. Start it

```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173
```

The README has the PowerShell equivalents.

## 4–5. Tests

| Suite | Passed | Failed |
|---|---|---|
| pytest (backend + AI) | 214 | 0 |
| Vitest + React Testing Library | 29 | 0 |
| Playwright E2E (workflows 1–4, responsive, keyboard) | 35 | 0 (two consecutive runs) |

Ruff, mypy, ESLint, Prettier, the TypeScript check and the production build are all clean. I also checked the frontend tests by deliberately breaking the copy button and the badge text; both breaks were caught.

## 6. Remaining issues

- The live benchmark and answer grading are still pending.
- BM25 sometimes adds a weakly related third entry.
- Intent detection is regex-based, so unusual phrasings can slip through.
- The cache is in memory and resets on restart.
- The support tool has no login.

## 7. Live benchmarking

**Not done.** No live provider call was made at any point.

## 8. Things you need to do yourself

1. **Run the live benchmark.** Put a key in `backend/.env`, then run `python ../eval/evaluation.py run`, `grade` and `report`. Paste the printed table into the README's live results table.
2. **Write the independent decision in `AI_NOTES.md`.** I left a template: only you know a decision you made against the AI. The three AI mistakes listed there are real and each has a regression test.
3. **Add your session logs to `ai-logs/`**, redacting anything sensitive first.
4. **Check the names.** `LICENSE` says "Shubham", but this machine's git identity is `ShahHet2812 <[email removed]>` and the commit used it. Change either if that isn't what you want.

## 9. Push to GitHub

```bash
gh repo create daily-brew-support --public --source=. --remote=origin
git push -u origin HEAD
```

Or create the repo on github.com and run `git remote add origin <url> && git push -u origin HEAD`. Commit again after steps 1–3 above.

## 10. Five-minute demo

1. **Dashboard (0:00–0:45):** the figures, delayed shipments and customers with several open tickets.
2. **Order Tracking (0:45–1:45):** search `[phone removed]` to show newest-first history and a delayed badge, then search `DL883201` to show the AWB match highlighted.
3. **Support Tickets (1:45–2:30):** open T501 to show the "packed" reply, edit it, copy it, and point out that nothing is sent.
4. **Brew Buddy (2:30–3:30):** ask the cold brew question to show sources, `cold brew kitne din chalega?`, "Where is my order?" (handed to support, no AI call) and "Who won the IPL?".
5. **Analytics (3:30–4:15):** the results table, explaining what is estimated and what is pending.
6. **AI mistake (4:15–5:00):** walk through one, for example "delivery" matching "liver", and show its test.

I'm planning the final report: ten items, kept concise but still easy to read.
~~~~

## 05 · Cursor

~~~~text
These notifications are about background dev-server tasks from earlier in the session. None of them needs follow-up:

- **Scaffold frontend and install deps:** succeeded. That was the original Vite setup.
- **Start backend on port 8010 and Start frontend dev server (exit 143):** exit 143 means the process received a stop signal. These are the two dev servers I shut down myself after the final commit.
- **Start backend API server (exit 1) and Start frontend dev server (exit 243):** these were early start attempts that failed. One hit port 8000, which your own uvicorn was already using; the other was started inside the sandbox. I restarted both on ports 8010 and 5173 back then.

Nothing is left running from my side, and I didn't touch your process on port 8000. To run the app, use the start commands in the README.

The two earlier background jobs, 40465 and 40466, were failed attempts from a port 8000 clash, and the two exits with code 143 were my own kill signals. None of these need any follow-up. I might check the reason for 40465 directly, but the summary already says port 8000, so it's fine as is.
~~~~

## 06 · Cursor

~~~~text
The brief is done on my side, and every check in section 8 passes on the committed code. It isn't ready to submit yet: four things only you can do are still open. Nothing has been pushed, published or sent. There are three local commits on top of the first submission (`6e76533`): `9ca8f4b`, `1cd67af` and `9d30f4f`. The working tree is clean.

**Final verification run**

| Check | Result |
|---|---|
| Backend: `pytest`, ruff, ruff format, mypy | 323 passed, 0 skipped; all clean |
| Frontend: `npm ci && npm run lint && npm run format:check && npm run typecheck && npm test && npm run build` | exit 0; 48 Vitest tests passed; 0 npm vulnerabilities |
| `npm run test:e2e` | 46 passed, 0 skipped, 0 retries |
| `SCREENSHOTS=1 npm run test:e2e` | 46 passed; screenshots regenerated |

**What changed in this last stretch**
- **Benchmarks recorded.** At 100,000 orders, lookups take well under a millisecond in the database. A page after 2,000 rows takes 0.65 ms against 0.38 ms for the first page. The parts that grow with the table are the dashboard figures (16 ms for stats, 47 ms for analytics) and the order history of a 500-order customer (38 ms p95). On the 1,000-order demo data every route is 0.2–1.3 ms slower than the first submission. All of this is written down as measured.
- **CI and docs.**
  - Written:
    - the CI workflow;
    - `docs/RUNBOOK.md` (environments, sign-in, release with migrations, backup and restore, per-process limits, retention);
    - `docs/SUBMISSION.md` (your checklist, the 4:45 recording script and the live-round guide);
    - a README rewrite, now explaining O(log n + k) instead of "17 comparisons", with before/after screenshots;
    - updates to `AGENTS.md` and `AI_NOTES.md`, and the `ai-logs` checklist.
  - I checked every command and test name these docs mention against the repo.
- **Bugs found while verifying, each fixed with a test that fails without the fix:**
  - Mock answers showed a made-up ₹ cost and counted it against the daily budget.
  - Crash logs recorded the raw request path, which can include order IDs.
  - Discarding an old reply draft left the next edit wrongly flagged as stale.
  - Production now also refuses to start with a daily budget of 0, which means no ceiling.
- **Dependency upgrade.** `npm ci` reported 2 critical and 1 moderate vulnerability, all in the test runner, Vitest. None reach the shipped app. Upgrading Vitest from 3.2.7 to 4.1.12 cleared them and keeps Node 20 support.
- **Mock evaluation rerun.** It ran at clean revision `1cd67af` as run `20261212T180352Z-66c1ae`. Prompts average about 2,388 estimated input tokens for the baseline against 351 for the optimised version, and the optimised version needs 9 model calls out of 15 instead of 15. These are estimates; no cost or savings claim is made.
- **Prices re-checked.** I re-fetched the Gemini prices and the rupee exchange rate today, because I had no record of the earlier check. Both match `config/model_pricing.json`.

**Your four decisions**
- **Local demo: ready.** It runs offline with no key or account, on fictional data.
- **Assignment submission: not ready yet.** Four things are yours:
  - write the "decision I made myself" section in `AI_NOTES.md`;
  - export and redact the AI session logs into `ai-logs/`;
  - record the walkthrough video;
  - push and submit.

  The live benchmark is optional. Without it, the README says plainly that only a mock rehearsal exists.
- **Optimization claim: not proven.** No live run or human grades exist, so the README and the Analytics page make no savings claim. It needs an API key, your go-ahead and a spend limit.
- **Production: not ready.** The safeguards are built and tested, but these remain open:
  - a real sign-in gateway;
  - decisions on data retention, backup schedule and log retention;
  - a screen-reader pass;
  - a backend dependency audit (`pip-audit` isn't installed here);
  - a first CI run on a host (the workflow was only checked locally).

  Budget, rate limits and cache are per server process, so production has to run one worker until those move to a shared store. The runbook spells this out.

**Five-minute reviewer walkthrough**
1. Read the README header, then `docs/IMPLEMENTATION_STATUS.md` from the Ledger table to the end.
2. Start the app with the README quick start, open the Dashboard, then click the first delayed order.
3. Open ticket T501: edit the reply, reload the page, then copy it.
4. In Brew Buddy, ask a brewing question, then "Where is my order?", and open "How this answer was produced".
5. Open Analytics to see the mock table, where cost and quality read "Unavailable".
6. Skim `docs/evidence/after/bench_100k.json` and `docs/RUNBOOK.md` section 5.

The resume point and the ordered list of your remaining steps are at the end of `docs/IMPLEMENTATION_STATUS.md`.

I'm putting together the final report now. It needs the four decisions, a ledger summary with counts and evidence paths, and any unresolved inputs, plus a five-minute walkthrough. I'll present submission readiness and production readiness separately and keep the whole thing easy to read.
~~~~

## 07 · Cursor

~~~~text
Both notifications are for leftovers from earlier in the session. Neither changes anything, and nothing needs doing.

- **The Playwright run that hung:** this is the end-to-end run that got stuck because the sandbox blocked its connections to its own local servers. I stopped it at the time, and every later run, including the final one, passed all 46 tests.
- **The search of the earlier chat log:** it found nothing about how the reply-draft bug was originally caught. So `AI_NOTES.md` keeps its careful wording: "caught in review of the draft code, before it was committed."

The repository is unchanged since the last commit (`9d30f4f`), and the working tree is clean.
~~~~

## 08 · User · Saturday, Dec 12, 2026, 11:58 PM (UTC+5:30)

~~~~text
some changes are been made to the codebase of the project
review it and comapare them to the requirement by the company
also confirm the project is production ready
do not change anything just find gaps if any
~~~~

## 09 · Cursor

~~~~text
The uncommitted work matches the support-tool and cost-control parts of the take-home. The project is not production-ready, and it is not ready to submit against the assignment as written.

These changes are local only. They sit on top of commit `9d30f4f` and are not committed. I reviewed the diff and the assignment PDF. I did not re-run the test suite.

## What changed

The new work does three things.

- Order history is paged. Search and `/orders/{id}/history` return at most 25 orders, with a cursor. An older match still appears immediately as a preview, and "Show more" brings it into the timeline. On 100,000 orders, the first 25 of a 500-order customer took 4.04 ms median and 5.46 ms p95.
- The daily chat budget is now one row in the database (`chat_spend`, migration `0003`). A call reserves its worst-case cost before the provider is contacted, then replaces that hold with the real cost. A crash or an unknown bill keeps the hold until midnight India time. This was tested on SQLite only.
- Brew Buddy routing is tighter. Tracking questions skip the model. "I still haven't opened my cold brew" is no longer treated as a late order. "Where is my coffee grown?" is out of scope. An angry wording and a calm wording of the same question no longer share a cache entry.

None of that removes a feature the assignment asks for. Search, newest-first history, editable replies, the two flags, and the 1-lakh answer are still there.

## Gaps against the company assignment

The PDF is `Tech Intern Take-home Assignment(1).pdf`. Part B is mandatory. Part C is the chosen second part. These are still open:

| Requirement | State |
|---|---|
| Part B: run baseline and your version on a real provider and fill the README table with input tokens, output tokens, ₹ per 1,000 questions, and latency | Open. The published table is mock run `20261212T182529Z-3590bd`. Output, cost, and latency are "Unavailable". The run is also labelled `9d30f4f+dirty`, so it does not match a commit. |
| Part B: mark each of the 15 answers good or bad yourself | Open. The "Good answers" column says "Not graded". |
| `AI_NOTES.md`: one decision you made against the AI, in your own words | Open. That section is still the placeholder. |
| `ai-logs/`: real exported session transcripts | Open. The folder only has a checklist. |
| 5-minute recording: demo, results table, and one AI mistake you caught | Open. |
| GitHub repo link | Open. Nothing has been pushed. |

Part C is met, with one place a reviewer can disagree. The PDF says to highlight orders that are "shipped more than 7 days ago and still not delivered." The sample order `DB10231` is shipped, ordered on 20 Nov 2026, and the demo clock is 27 Nov 2026, so it is more than 7 days old by the only date in `orders.csv`. The app does not flag it as delayed. It is in "Dispatch date unavailable", because the original CSV has no dispatch time and the code refuses to invent one. That is a defensible choice, and it is tested. It is also a visible difference from the sample row in the PDF.

Part A was not required once Part C was chosen.

## Production readiness

It is not production-ready. The app will refuse to boot in production with the demo settings, which is the right guard. The things required to run it for real staff are not done.

- These fixes are not in a commit. Deploying `9d30f4f` would not include the shared budget or paged history.
- Staff sign-in is specified for a gateway and tested with headers. No gateway is set up. The demo treats every visitor as an admin.
- The chat budget is shared across processes on one database file. The rate limit, answer cache, and metrics are still private to each process and reset on restart. The runbook still says to run one worker.
- The Postgres insert path in the budget code has not been run. The tests and the benchmark use SQLite.
- A crashed call, or a response whose bill is unknown, keeps the full reserved amount for the rest of the India day. There is no admin action to release that hold. A provider-side spend cap is still required. The in-app number is an estimate.
- Backend packages have not been audited. `pip-audit` is not installed.
- CI has been checked locally and has never run on a host.
- Backup frequency, where backups live, and how long orders, tickets, and logs are kept are still written as decisions for an owner.
- No screen-reader pass has been done.

The local demo is in good shape for a walkthrough: it runs offline, on fictional data, with the exception queues, ticket replies, and Brew Buddy routes covered by tests. Submission and production are separate, and both still have the gaps above.
~~~~

## 10 · User · Sunday, Dec 13, 2026, 12:13 AM (UTC+5:30)

~~~~text
review all again
do not change the code just the gaps again
~~~~

## 11 · Cursor

~~~~text
The tree is clean at `47592f4`, and nothing is pushed. There is no git remote. The mock table now matches committed code (`de46697`, run `20261212T184205Z-b562ec`). The gaps below are what is still open.

## Assignment

The company PDF still requires these, and they are not done:

- A real provider run. The README table is still the offline mock: about 2,388 versus 349 estimated input tokens, 15 versus 9 calls. Output tokens, cost, latency, and answer quality are Unavailable.
- Hand grades for all 15 questions, on both versions. The "Good answers" column says "Not graded".
- Your own paragraph in `AI_NOTES.md` about a decision you made against the AI. That section is still the placeholder.
- Real session exports in `ai-logs/`. The folder only has the checklist.
- The 5-minute recording, and a GitHub link.

Part C is in place: search, newest-first history with "Show more", an editable reply, both flags, and the 1-lakh answer.

One difference from the PDF remains. The sample order `DB10231` is shipped and more than 7 days old by its order date, which is the only date in the original CSV. It is not in the confirmed "Delayed shipments" count. It appears under "Dispatch date unavailable" with the label "Estimated delay — verify dispatch", because the app will not invent a dispatch time. Confirmed delays use a real `shipped_at` only.

## Production

It is not production-ready.

- The demo has no real sign-in. Production expects a staff gateway, and none is deployed.
- The daily chat budget is shared through the database and was tested on SQLite only. The rate limit, answer cache, and metrics are still per process and reset on restart, so the runbook still limits you to one worker.
- A crashed call, or a reply whose bill is unknown, keeps the full reserved amount until midnight India time. Nothing in the console releases that hold. The in-app figure is an estimate, so a provider-side spend cap is still required.
- Backend packages have not been audited. CI has never run on a host. Backup location, backup frequency, and how long orders, tickets, and logs are kept are still undecided. No screen-reader pass has been done.
~~~~
