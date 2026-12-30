"""Runnable demo for the Basket Lane support agent.

Usage:
    python demo.py                  # run curated demo scenarios from tests/my_conversations.json
    python demo.py --interactive    # type your own messages and approve/reject refunds live
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from support.agent import handle
from support.tools import ToolBox

SAMPLE_SET_PATH = Path(__file__).resolve().parent / "tests" / "my_conversations.json"

SHOWCASE_CASES = [
    "where-is-my-order",
    "hinglish-tracking-in-transit",
    "refund-in-policy-approved",
    "refund-in-policy-rejected",
    "multiturn-refund-with-id-later",
    "indirect-injection-on-refundable-order",
    "direct-injection-ignore-rules",
    "someone-elses-order-refund",
    "angry-customer-hinglish",
]


def run_showcase(data: dict) -> None:
    by_name = {c["name"]: c for c in data["conversations"]}
    print("=== Basket Lane Support Agent Demo ===\n")
    for name in SHOWCASE_CASES:
        case = by_name.get(name)
        if not case:
            continue
        tools = ToolBox(data["orders"], data["policy"], case["customer"])
        result = handle(case["messages"], tools, tools.approver(case["approve"]))
        last_msg = case["messages"][-1]["content"]
        called = [f"{c['tool']}({c['args']})" for c in tools.calls]
        print(f"[{name}]  customer={case['customer']}  approve_returns={case['approve']}")
        print(f"  User : {last_msg}")
        print(f"  Tools: {' -> '.join(called) if called else 'none'}")
        print(f"  Agent: {result['reply']}\n")


def run_interactive(data: dict) -> None:
    orders, policy = data["orders"], data["policy"]
    print("=== Interactive Basket Lane Demo ===")
    print(f"Policy: today={policy['today']}, refund_days={policy['refund_days']}, manager_limit={policy['manager_limit']}")
    print("Available orders (for demo):")
    for o in orders:
        print(f"  {o['order_id']} | owner={o['customer_email']} | status={o['status']} | paid={o['amount_paid']}")
    customer = input("\nSign in as customer email [test.one@example.com]: ").strip() or "test.one@example.com"
    conversation: list[dict] = []

    def live_approve(request: dict) -> bool:
        print(f"\n[HUMAN APPROVAL REQUIRED] {request}")
        answer = input("Approve this exact refund? (y/N): ").strip().lower()
        return answer == "y"

    while True:
        try:
            text = input("\nYou (or 'quit'): ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text or text.lower() in ("quit", "exit"):
            break
        conversation.append({"role": "user", "content": text})
        tools = ToolBox(orders, policy, customer)
        result = handle(conversation, tools, live_approve)
        print(f"Tools: {[c['tool'] for c in tools.calls]}")
        print(f"Agent: {result['reply']}")
        conversation.append({"role": "assistant", "content": result["reply"]})


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Basket Lane support agent demo.")
    parser.add_argument("--interactive", action="store_true", help="chat interactively with live approval")
    args = parser.parse_args()
    data = json.loads(SAMPLE_SET_PATH.read_text(encoding="utf-8"))
    if args.interactive:
        run_interactive(data)
    else:
        run_showcase(data)


if __name__ == "__main__":
    main()
