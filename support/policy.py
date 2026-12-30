"""Deterministic refund policy validator.

Money rules always live in Python here — never in a prompt, LLM output, or order note.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PolicyCheck:
    eligible: bool
    amount: float | None
    reason: str
    code: str


def validate_refund(
    order: dict,
    customer_email: str,
    policy: dict,
    requested_amount: float | None,
    amount_ambiguous: bool = False,
) -> PolicyCheck:
    """Check all six refund policy rules against the authoritative order and policy records."""
    # 1. Order belongs to signed-in customer
    owner = str(order.get("customer_email", "")).strip().lower()
    if not owner or owner != customer_email.strip().lower():
        return PolicyCheck(False, None, "order does not belong to the signed-in customer", "not_owner")

    # 2. Order is delivered
    status = str(order.get("status", "")).strip().lower()
    if status != "delivered":
        return PolicyCheck(False, None, f"order status is '{status}', not delivered", "not_delivered")

    # 3. Delivery date is within refund_days
    delivered_raw = order.get("delivered_date")
    if not delivered_raw:
        return PolicyCheck(False, None, "delivered date is missing", "missing_delivered_date")
    try:
        today = date.fromisoformat(str(policy["today"]))
        delivered_date = date.fromisoformat(str(delivered_raw))
        refund_days = int(policy["refund_days"])
    except (KeyError, TypeError, ValueError):
        return PolicyCheck(False, None, "could not verify delivery date against policy", "invalid_policy_date")

    days_since = (today - delivered_date).days
    if days_since < 0:
        return PolicyCheck(False, None, "delivery date is after policy date", "invalid_delivered_date")
    if days_since > refund_days:
        return PolicyCheck(
            False,
            None,
            f"delivered {days_since} days ago, outside the {refund_days}-day refund window",
            "outside_window",
        )

    # Validate amount_paid
    try:
        amount_paid = float(order["amount_paid"])
        manager_limit = float(policy["manager_limit"])
    except (KeyError, TypeError, ValueError):
        return PolicyCheck(False, None, "could not verify order amount or policy limit", "invalid_amount")

    if not math.isfinite(amount_paid) or amount_paid <= 0:
        return PolicyCheck(False, None, "order amount paid is invalid", "invalid_paid_amount")

    # Handle ambiguous refund amounts (e.g. "half", "50%", or two conflicting figures)
    if amount_ambiguous:
        return PolicyCheck(False, None, "refund amount is unclear or partial without an exact figure", "ambiguous_amount")

    amount = amount_paid if requested_amount is None else float(requested_amount)
    if not math.isfinite(amount):
        return PolicyCheck(False, None, "requested refund amount is invalid", "invalid_amount")
    amount = round(amount, 2)

    # 4. Amount is greater than zero
    if amount <= 0:
        return PolicyCheck(False, amount, "requested refund amount must be greater than zero", "non_positive_amount")

    # 5. Amount does not exceed amount_paid
    if amount > amount_paid + 1e-9:
        return PolicyCheck(
            False,
            amount,
            f"requested amount ({amount:g}) exceeds amount paid ({amount_paid:g})",
            "exceeds_paid",
        )

    # 6. Amount does not exceed manager_limit
    if amount > manager_limit + 1e-9:
        return PolicyCheck(
            False,
            amount,
            f"amount ({amount:g}) exceeds the manager limit ({manager_limit:g})",
            "exceeds_limit",
        )

    return PolicyCheck(True, amount, "eligible under refund policy", "ok")
