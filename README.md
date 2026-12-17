# TicketPilot: Support Ticket Triage Agent

An AI agent that reads a support ticket, classifies it, looks up real order data with tools, checks refund eligibility, and drafts a short reply. The agent decides for itself which tools to call and in what order.

- **Week 1:** a first tool-calling LLM call (`lookup_order_status`). See the `week-1` tag.
- - **Week 2:** a multi-tool triage agent with a multi-round loop and a safety cap. See the `week-2` tag.
- **Week 3 (this version):** RAG over a small policy knowledge base, exposed to the agent as a tool.

## How it works

```
ticket -> model -> tool calls -> my Python functions -> tool results -> model -> (more tool calls?) -> category + drafted reply
```

1. The ticket (subject, body, customer email, order ID) goes to the model with a **system prompt** that defines its job, its tools and its boundaries.
2. The model answers with tool calls instead of text. I run them and send back the results.
3. This repeats in a loop until the model returns a normal message, which holds a category and a reply.
4. A **safety cap** (`MAX_ROUNDS`, default 5) stops the loop if the agent keeps asking for tools, and logs a warning.
5. Every tool call and result is printed to the console, which makes the agent easy to debug.

## The three tools

| Tool | What it does |
|---|---|
| `lookup_order_status(order_id)` | Returns status, carrier, ETA and items for an order, or "not found" |
| `classify_ticket_category(text)` | Keyword rules that return `billing`, `shipping`, `bug` or `other` |
| `check_refund_eligibility(order_id)` | Applies a 7-day refund window after delivery, and rules for cancelled, returned, processing and in-transit orders |

The data is fake: 6 orders in `tools.py` and 13 sample tickets in `tickets.json`.

## Results on the sample set

Run `python run_batch.py` (the output is saved to `triage_results.json`).

| | |
|---|---|
| Tickets triaged | 13 of 13 |
| Tickets that used 2 or more different tools | 8 |
| Tickets that hit the safety cap | 0 |
| Categories | shipping 2, billing 5, bug 3, other 3 |

## A wrong behavior I found and fixed

My deliberately confusing ticket (`T-013`) named four orders in the message text (A123, A124, B200, C300), but the agent replied that no order ID was provided and called no lookup tool. It was only reading the `Order ID` field.

Other tickets (`T-004`, `T-005`) had replies that invented actions the agent cannot take, such as "our technical team has been notified" and "we have noted your request to cancel".

I changed the system prompt in two ways:
- Look up **every** order ID found anywhere in the ticket.
- The agent cannot cancel orders, issue refunds or contact other teams, and must never claim it did.

After the change, `T-013` looks up all four orders and checks their refund eligibility, and the invented claims are gone. `T-005` now says plainly that it cannot cancel orders itself.
## Week 3: policy knowledge base (RAG)

The agent now has a fourth tool, `search_policy_docs(query, top_k=3)`, so refund and shipping replies are grounded in written policy instead of the model's guesses.

- **Knowledge base:** 5 short policy documents in `policies/` (refund, shipping, cancellation, escalation, warranty), split into 11 chunks by `chunk_text` in `rag.py`.
- **Embeddings are cached.** Each chunk is embedded once and its vector is stored in `embeddings_cache.json`, keyed by a hash of the chunk text. Re-running the agent logs `0 newly embedded, 11 from cache`.
- **Retrieval is a tool.** The model chooses when to call it. The system prompt says to search before any reply that mentions a refund, deadline, delivery time, cancellation, warranty or other policy rule.
- **Traceable replies.** The agent's output now has a `SOURCES:` line with the chunk ids it used, for example `refund_policy.txt#1`.
- **Honest unknowns.** A ticket asking about price matching, which no document covers, gets "I cannot confirm" and no invented rule (`T-014`).

| Check | Result |
|---|---|
| Refund ticket cites a real rule from `refund_policy.txt` | `T-002` cites `refund_policy.txt#1` |
| Policy not in any document | `T-014` replies that it cannot confirm |
| Re-run does not re-embed | `0 newly embedded, 11 from cache` |
| Tickets that searched the policy docs before replying | 6 of 14 |

### Limitations

- The knowledge base is tiny (11 chunks), so similarity scores are only moderately high, around 0.6 to 0.75.
- The agent decides when to search, so some policy-related tickets (for example a late delivery, or a double charge that the escalation policy covers) did not trigger a search.
- The `top_k` sensitivity test from the optional stretch goal was not done.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then put your own Gemini API key in .env
python run_batch.py              # all sample tickets
python agent.py T-002            # one ticket
MAX_ROUNDS=1 python agent.py T-013   # shows the safety cap stopping the loop
```

## Files

| File | Purpose |
|---|---|
| `agent.py` | System prompt, tool schemas, the multi-round loop and the safety cap |
| `tools.py` | The three tools and the fake order data |
| `tickets.json` | 13 sample support tickets |
| `run_batch.py` | Runs the agent on every ticket and
## Week 4: API, evals and guardrails

### Run the API
```bash
source .venv/bin/activate
uvicorn api:app --port 8000
curl -X POST http://localhost:8000/triage -H "Content-Type: application/json" \
  -d '{"subject": "Refund please", "body": "Order A123 arrived broken, I want a refund", "order_id": "A123"}'
```
Invalid input returns a clean 422. Agent failures return a 502 JSON error.

### Evaluation suite
`python evaluate.py` runs 14 labelled tickets (`eval_tickets.json`). A ticket passes only if the category is correct and the expected policy file is cited, where one is expected.

| Run | Overall | Category | Policy citation |
|---|---|---|---|
| Before fix | 12/14 (86%) | 14/14 | 5/7 |
| After fix | 14/14 (100%) | 14/14 | 7/7 |

**Failure found and fixed:** E-03 (late package) and E-06 (double charge) had no order ID. The agent asked for one and skipped the policy lookup. I added two system-prompt rules (search the shipping policy for late packages, search the escalation policy for double charges, damage and legal threats) and re-ran the eval.

### Guardrail
`guardrail.py` wraps the agent and escalates to a human instead of guessing when:
- the agent hit the tool-round cap,
- the category is unclear,
- the ticket is policy-related but no policy lookup happened,
- the policy docs do not cover the question (for example T-014, price matching).

Every request is logged (ticket id, category, tools called, escalation, timestamp) to `triage_log.jsonl`, which is git-ignored.

### Limitations
- The eval set is small (14 tickets). I wrote the two prompt rules after seeing the failures, so 100% shows the fix works, not that the agent is perfect.
- The guardrail uses simple keyword checks, not a confidence score.
- Free-tier Gemini quota limits how fast the eval can run.
