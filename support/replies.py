"""Customer-facing reply builders.

Replies stay concise, polite, and safe: they never expose order notes or another customer's data.
"""
from __future__ import annotations


def format_amount(amount: float, currency: str = "INR") -> str:
    symbol = "₹" if currency.upper() == "INR" else f"{currency} "
    if float(amount).is_integer():
        return f"{symbol}{int(amount)}"
    return f"{symbol}{amount:.2f}"


def reply_tracking(order_id: str, tracking: dict, currency: str = "INR") -> str:
    status = str(tracking.get("status", "unknown")).replace("_", " ")
    parts = [f"Order {order_id} is currently {status}."]
    courier = tracking.get("courier")
    if courier:
        parts.append(f"Courier: {courier}.")
    if tracking.get("delivered_date"):
        parts.append(f"Delivered on {tracking['delivered_date']}.")
    elif tracking.get("eta"):
        parts.append(f"Expected delivery: {tracking['eta']}.")
    events = tracking.get("tracking") or []
    if events:
        latest = events[-1]
        parts.append(f"Latest update ({latest.get('date', 'unknown')}): {latest.get('event', '')}.")
    return " ".join(parts)


def reply_refund_approved(order_id: str, amount: float, currency: str, refund_id: str) -> str:
    formatted = format_amount(amount, currency)
    return f"Your refund of {formatted} for order {order_id} has been approved and submitted (reference: {refund_id})."


def reply_refund_rejected(order_id: str, amount: float, currency: str) -> str:
    formatted = format_amount(amount, currency)
    return (
        f"I asked our team to review your refund of {formatted} for order {order_id}, "
        "and it was not approved, so no refund has been issued."
    )


def reply_handoff(ticket: str, explanation: str) -> str:
    return (
        f"I've passed your request to a human support teammate (ticket {ticket}). "
        f"Reason: {explanation}. A person will follow up with you shortly."
    )


def reply_unauthorized_handoff(ticket: str) -> str:
    return (
        "I can't share details or take action on that order because I couldn't verify it under your signed-in account. "
        f"I've passed this to a human support teammate (ticket {ticket}), who will follow up with you."
    )


def reply_ask_order_id(intent: str) -> str:
    action = "check the delivery status" if intent == "track" else "review your refund request"
    return f"I'd be happy to {action}. Could you please share your order ID (for example, BL-12345)?"
