"""Tools that the support agent can call."""

from datetime import date

# Fixed "today" so the demo gives the same answers every time it runs.
TODAY = date(2026, 12, 16)
REFUND_WINDOW_DAYS = 7

ORDERS = {
    "A123": {"order_id": "A123", "status": "shipped", "carrier": "BlueDart", "eta": "2026-12-20", "items": ["Wireless mouse"]},
    "A124": {"order_id": "A124", "status": "processing", "carrier": None, "eta": "2026-12-24", "items": ["USB-C hub", "HDMI cable"]},
    "B200": {"order_id": "B200", "status": "delivered", "carrier": "Delhivery", "eta": "2026-12-12", "items": ["Laptop stand"]},
    "B201": {"order_id": "B201", "status": "cancelled", "carrier": None, "eta": None, "items": ["Mechanical keyboard"]},
    "C300": {"order_id": "C300", "status": "out for delivery", "carrier": "Ecom Express", "eta": "2026-12-17", "items": ["Phone case"]},
    "C301": {"order_id": "C301", "status": "returned", "carrier": "BlueDart", "eta": None, "items": ["Webcam"]},
}

# Simple keyword rules. The first category with a matching keyword wins.
CATEGORY_KEYWORDS = {
    "bug": ["crash", "error", "bug", "not working", "broken", "keeps loading", "freezes"],
    "billing": ["charge", "charged", "invoice", "payment", "billing", "gst", "refund", "money"],
    "shipping": ["where is my order", "deliver", "delivery", "shipping", "tracking", "package", "arrive", "shipped"],
}


def lookup_order_status(order_id: str) -> dict:
    """Look up the current shipping status of an order by its ID."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"found": False, "error": f"No order found with ID {order_id}"}
    return {"found": True, **order}


def classify_ticket_category(text: str) -> dict:
    """Classify a support ticket as billing, shipping, bug or other using keyword rules."""
    lowered = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in lowered:
                return {"category": category, "matched_keyword": keyword}
    return {"category": "other", "matched_keyword": None}


def check_refund_eligibility(order_id: str) -> dict:
    """Check whether an order can be refunded, based on its status and the 7-day refund window."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"order_id": order_id, "eligible": False, "reason": "Order not found"}

    status = order["status"]
    if status == "delivered":
        days = (TODAY - date.fromisoformat(order["eta"])).days
        if days <= REFUND_WINDOW_DAYS:
            return {"order_id": order["order_id"], "eligible": True, "reason": f"Delivered {days} days ago, inside the {REFUND_WINDOW_DAYS}-day refund window"}
        return {"order_id": order["order_id"], "eligible": False, "reason": f"Delivered {days} days ago, outside the {REFUND_WINDOW_DAYS}-day refund window"}
    if status == "cancelled":
        return {"order_id": order["order_id"], "eligible": True, "reason": "Order was cancelled before shipping, so a full refund applies"}
    if status == "returned":
        return {"order_id": order["order_id"], "eligible": True, "reason": "Return received, refund is processed in 5-7 business days"}
    if status == "processing":
        return {"order_id": order["order_id"], "eligible": False, "reason": "Order has not shipped yet, cancel it instead of refunding"}
    return {"order_id": order["order_id"], "eligible": False, "reason": f"Order is {status}, refunds open after delivery"}