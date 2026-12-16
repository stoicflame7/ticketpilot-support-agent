"""Tools that the support agent can call."""

ORDERS = {
    "A123": {"order_id": "A123", "status": "shipped", "carrier": "BlueDart", "eta": "2026-12-20", "items": ["Wireless mouse"]},
    "A124": {"order_id": "A124", "status": "processing", "carrier": None, "eta": "2026-12-24", "items": ["USB-C hub", "HDMI cable"]},
    "B200": {"order_id": "B200", "status": "delivered", "carrier": "Delhivery", "eta": "2026-12-12", "items": ["Laptop stand"]},
    "B201": {"order_id": "B201", "status": "cancelled", "carrier": None, "eta": None, "items": ["Mechanical keyboard"]},
    "C300": {"order_id": "C300", "status": "out for delivery", "carrier": "Ecom Express", "eta": "2026-12-17", "items": ["Phone case"]},
    "C301": {"order_id": "C301", "status": "returned", "carrier": "BlueDart", "eta": None, "items": ["Webcam"]},
}


def lookup_order_status(order_id: str) -> dict:
    """Look up the current shipping status of an order by its ID."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"found": False, "error": f"No order found with ID {order_id}"}
    return {"found": True, **order}