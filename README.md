# TicketPilot: Support Ticket Triage Agent

An AI agent that reads a support ticket, classifies it, looks up real order data with tools, checks refund eligibility, and drafts a short reply. The agent decides for itself which tools to call and in what order.

- **Week 1:** a first tool-calling LLM call (`lookup_order_status`). See the `week-1` tag.
- **Week 2 (this version):** a multi-tool triage agent with a multi-round loop and a safety cap.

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