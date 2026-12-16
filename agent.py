import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools import lookup_order_status

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Tool schema: the model only sees this description, never the Python code.
order_tool = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="lookup_order_status",
            description="Look up the current shipping status of an order by its ID.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "order_id": types.Schema(
                        type=types.Type.STRING,
                        description="The order ID, for example A123",
                    )
                },
                required=["order_id"],
            ),
        )
    ]
)

# Maps a tool name from the model to the real Python function.
TOOLS = {"lookup_order_status": lookup_order_status}

# We run the tools ourselves, so automatic calling is turned off.
config = types.GenerateContentConfig(
    tools=[order_tool],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)

MAX_ROUNDS = 5


def run_agent(question: str) -> str:
    """Send a question, run any tools the model asks for, and return its final answer."""
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]

    for _ in range(MAX_ROUNDS):
        response = client.models.generate_content(model=MODEL, contents=contents, config=config)
        calls = response.function_calls

        if not calls:
            return response.text

        print(f"MODEL ASKED FOR: {[(c.name, dict(c.args)) for c in calls]}")

        # Keep the model's own tool-call turn in the history, then add our results.
        contents.append(response.candidates[0].content)
        result_parts = []
        for call in calls:
            result = TOOLS[call.name](**call.args)
            print(f"TOOL RESULT: {result}")
            result_parts.append(types.Part.from_function_response(name=call.name, response=result))
        contents.append(types.Content(role="user", parts=result_parts))

    return "Stopped: the model kept asking for tools."


if __name__ == "__main__":
    questions = sys.argv[1:] or [
        "What's the status of order A123?",
        "Where is my order ZZZ999?",
    ]
    for q in questions:
        print(f"\nQUESTION: {q}")
        print(f"ANSWER: {run_agent(q)}")