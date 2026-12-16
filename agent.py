import json
import os
import re
import sys
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools import check_refund_eligibility, classify_ticket_category, lookup_order_status

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Safety cap: a confused agent can never loop forever.
MAX_ROUNDS = int(os.environ.get("MAX_ROUNDS", "5"))

SYSTEM_PROMPT = """You are a support ticket triage agent for an online electronics store.

For every ticket:
1. Call classify_ticket_category with the ticket subject and body to get a category.
2. Find every order ID mentioned, either in the Order ID field or anywhere in the ticket text,
   and call lookup_order_status for each one.
3. If the customer asks about a refund or money back, also call check_refund_eligibility for that order.
   Always check order and refund status before replying about a refund.
4. Only state facts that come from tool results. Never invent order details, dates or policies.
5. If an order is not found, say so and ask the customer to double-check the order ID.
6. You cannot cancel orders, issue refunds, or contact other teams. Never say that you have done these
   things, or that a team has been notified. Describe the next step without claiming any action has
   already been taken.

Then write your final answer in exactly this format and nothing else:
CATEGORY: <billing, shipping, bug or other>
REPLY: <a short, polite reply of 2 to 4 sentences addressed to the customer>"""
def declare(name: str, description: str, param: str, param_description: str) -> types.FunctionDeclaration:
    """Describe a tool that takes one string parameter."""
    return types.FunctionDeclaration(
        name=name,
        description=description,
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={param: types.Schema(type=types.Type.STRING, description=param_description)},
            required=[param],
        ),
    )


TOOL_DECLARATIONS = [
    declare(
        "lookup_order_status",
        "Look up the current shipping status of an order by its ID.",
        "order_id",
        "The order ID, for example A123",
    ),
    declare(
        "classify_ticket_category",
        "Classify a support ticket as billing, shipping, bug or other using keyword rules. Pass the full ticket text.",
        "text",
        "The ticket subject and body",
    ),
    declare(
        "check_refund_eligibility",
        "Check whether an order can be refunded, based on its status and the 7-day refund window.",
        "order_id",
        "The order ID, for example B200",
    ),
]

# Maps a tool name from the model to the real Python function.
TOOLS = {
    "lookup_order_status": lookup_order_status,
    "classify_ticket_category": classify_ticket_category,
    "check_refund_eligibility": check_refund_eligibility,
}

# We run the tools ourselves, so automatic calling is turned off.
config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)


def run_tool(name: str, args: dict) -> dict:
    """Run one requested tool, returning an error instead of crashing on bad requests."""
    handler = TOOLS.get(name)
    if handler is None:
        return {"error": f"Unknown tool {name}"}
    try:
        return handler(**args)
    except TypeError as e:
        return {"error": f"Bad arguments for {name}: {e}"}


def parse_final(text: str) -> tuple[str | None, str | None]:
    """Pull the category and reply out of the model's final message."""
    category = re.search(r"CATEGORY:\s*(\w+)", text)
    reply = re.search(r"REPLY:\s*(.*)", text, re.DOTALL)
    return (
        category.group(1).lower() if category else None,
        reply.group(1).strip() if reply else text.strip() or None,
    )

MIN_SECONDS_BETWEEN_CALLS = 4  # keeps us under the free tier's per-minute limit
RETRY_WAITS = [15, 30, 60]
_last_call = 0.0


def generate(contents: list) -> types.GenerateContentResponse:
    """Call the model, spacing calls out and retrying when the API is busy or rate limited."""
    global _last_call
    for attempt in range(len(RETRY_WAITS) + 1):
        pause = MIN_SECONDS_BETWEEN_CALLS - (time.time() - _last_call)
        if pause > 0:
            time.sleep(pause)
        _last_call = time.time()
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except Exception as e:
            transient = any(code in str(e) for code in ("429", "500", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"))
            if not transient or attempt == len(RETRY_WAITS):
                raise
            delay = RETRY_WAITS[attempt]
            print(f"  API busy or rate limited, retrying in {delay}s...")
            time.sleep(delay)
    raise RuntimeError("unreachable")
def triage_ticket(ticket: dict) -> dict:
    """Run the agent on one ticket and return its category, reply and which tools it used."""
    prompt = (
        f"Ticket {ticket['id']}\n"
        f"Subject: {ticket['subject']}\n"
        f"Body: {ticket['body']}\n"
        f"Customer email: {ticket['customer_email']}\n"
        f"Order ID: {ticket['order_id'] or 'none given'}"
    )
    contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]
    tools_called: list[str] = []
    for round_number in range(1, MAX_ROUNDS + 1):
        response = generate(contents)
        calls = response.function_calls

        if not calls:
            category, reply = parse_final(response.text or "")
            return {"category": category, "reply": reply, "tools_called": tools_called, "rounds": round_number, "hit_cap": False}

        # Keep the model's own tool-call turn in the history, then add our results.
        contents.append(response.candidates[0].content)
        result_parts = []
        for call in calls:
            args = dict(call.args)
            result = run_tool(call.name, args)
            tools_called.append(call.name)
            print(f"  [round {round_number}] {call.name}({args}) -> {result}")
            result_parts.append(types.Part.from_function_response(name=call.name, response=result))
        contents.append(types.Content(role="user", parts=result_parts))

    print(f"  WARNING: hit the safety cap of {MAX_ROUNDS} tool-call rounds, stopping.")
    return {"category": None, "reply": None, "tools_called": tools_called, "rounds": MAX_ROUNDS, "hit_cap": True}


if __name__ == "__main__":
    ticket_id = sys.argv[1] if len(sys.argv) > 1 else "T-002"
    with open("tickets.json", encoding="utf-8") as f:
        tickets = json.load(f)
    ticket = next(t for t in tickets if t["id"] == ticket_id)

    print(f"{ticket['id']}: {ticket['subject']}")
    result = triage_ticket(ticket)
    print(f"  CATEGORY: {result['category']}")
    print(f"  TOOLS: {result['tools_called']}")
    print(f"  REPLY: {result['reply']}")