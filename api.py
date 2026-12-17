import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

from guardrail import safe_triage

app = FastAPI(title="TicketPilot")


class TicketIn(BaseModel):
    id: str = "T-API"
    subject: str
    body: str
    customer_email: str = "unknown@example.com"
    order_id: str | None = None

    @field_validator("subject", "body")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value.strip()


@app.post("/triage")
def triage(ticket: TicketIn):
    """Run the triage agent on one ticket. Invalid input gets a clean 422, agent failures a clean 502."""
    started = time.time()
    try:
        result = safe_triage(ticket.model_dump())
    except Exception as e:
        return JSONResponse(
            status_code=502,
            content={"error": "The triage agent failed. Please try again.", "detail": str(e)[:200]},
        )
    return {"ticket_id": ticket.id, **result, "seconds": round(time.time() - started, 1)}