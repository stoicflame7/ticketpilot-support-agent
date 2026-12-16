# TicketPilot: Week 1, My First Tool-Calling LLM Call

A small Python script where a language model decides to call a function I wrote, instead of only replying with text. This is the core mechanic of every AI agent, and it is the base for TicketPilot, a support ticket triage agent.

## What is a tool call?

A language model can only produce text. A **tool call** lets it ask *my code* to do something real, such as looking up data, and then use the result in its answer.

1. I describe a function to the model with a **tool schema**: a name, a description and its parameters. The model never sees the Python code, only this description.
2. I send the user's question together with the schema.
3. If the question needs the tool, the model replies with a **tool call** (the tool name and its arguments, for example `order_id = "A123"`) instead of an answer.
4. My code runs the real function with those arguments.
5. I send the function's result back to the model as a **tool response**.
6. The model writes the final natural-language answer from that result.

```
question -> model -> tool call -> my Python function -> tool result -> model -> final answer
```

## What is in this repo

| File | Purpose |
|---|---|
| `tools.py` | `lookup_order_status(order_id)`, backed by 6 fake orders |
| `agent.py` | The tool schema and the loop that runs tool calls and returns the final answer |
| `.env.example` | The environment variables needed (the real `.env` is never committed) |
| `requirements.txt` | Python dependencies |

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then put your own Gemini API key in .env
python agent.py
```

Or ask your own question: `python agent.py "Is order B201 delivered?"`

## Example output

```
QUESTION: What's the status of order A123?
MODEL ASKED FOR: [('lookup_order_status', {'order_id': 'A123'})]
TOOL RESULT: {'found': True, 'order_id': 'A123', 'status': 'shipped', 'carrier': 'BlueDart', 'eta': '2026-12-20', 'items': ['Wireless mouse']}
ANSWER: Order A123 (containing a Wireless mouse) has been shipped via BlueDart and is expected to arrive by December 20, 2026.

QUESTION: Where is my order ZZZ999?
MODEL ASKED FOR: [('lookup_order_status', {'order_id': 'ZZZ999'})]
TOOL RESULT: {'found': False, 'error': 'No order found with ID ZZZ999'}
ANSWER: I couldn't find an order with the ID "ZZZ999". Could you please double-check the order number and try again?
```

The tool-call step appears before the final answer, and for an unknown order the model reports honestly that nothing was found instead of guessing.

## Notes

- The API key lives only in `.env`, which is git-ignored.
- Automatic function calling is turned off on purpose, so the code shows each step of the loop.
- The loop stops after 5 rounds, so a model that keeps asking for tools cannot run forever.
- Built with the Google Gemini API (`google-genai`).