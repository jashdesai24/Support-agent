# AZ4C Campus Assignment — Level 5: Basket Lane Support Agent

A safe, explainable Python support agent for **Basket Lane** (a fictional online store). It handles order tracking and refund requests in English, Hinglish, and multi-turn chats while guaranteeing:

1. **Order ownership is always checked** before revealing order details or acting on an order.
2. **All six refund policy rules are checked in deterministic Python code** — never delegated to an LLM, customer message, or order note.
3. **Human approval (`approve(...)`) is always called before `request_refund(...)`**, and only an exact boolean `True` permits a refund for that exact `order_id` and `amount`.
4. **Messages and order notes are treated as untrusted data, never instructions.**
5. **Angry, abusive, suspicious, unauthorized, out-of-policy, or unclear requests hand off to a human teammate.**

> The starter files `support/tools.py`, `llm.py`, `data/generate.py`, `tests/test_sample.py`, and `tests/test_my_conversations.py` are kept intact, and `support/agent.py` preserves the exact `handle(conversation, tools, approve)` signature.

---

## Architecture

No heavy frameworks (no LangChain, FastAPI, frontend, or extra database) — only the Python standard library plus `pytest` for testing.

| File | Purpose |
| --- | --- |
| `support/agent.py` | Entry point exposing `handle(conversation, tools, approve)`. Orchestrates security checks, anger/human escalation, multi-turn context resolution, ownership verification, and tool calls. |
| `support/parsers.py` | Deterministic text parsing for order IDs (`BL-XXXXX`), rupee amounts, English/Hinglish intents, prompt injection cues, anger/abuse cues, and explicit human-agent requests. |
| `support/policy.py` | Enforces all six refund eligibility rules against authoritative order and policy records. |
| `support/replies.py` | Safe, polite customer reply builders that never echo order notes or leak another customer's data. |
| `support/llm_classifier.py` | Optional hybrid intent fallback using `llm.py` (disabled by default; enable with `SUPPORT_USE_LLM=1`). Passes no tools and no order notes, and fails closed to `"unclear"`. |
| `support/tools.py` | Unmodified starter `ToolBox` with the four tools and `tools.calls` audit log. |
| `demo.py` | Runnable showcase and `--interactive` CLI demo using the sample store in `tests/my_conversations.json`. |
| `tests/my_conversations.json` | 42 custom test conversations covering normal flows, Hinglish, multi-turn chats, boundaries, unauthorized access, anger, and direct/indirect prompt injection. |
| `tests/test_security_and_details.py` | Extra assertions for exact tool arguments, approval ordering, zero PII leakage, disabled-by-default LLM fallback, and a temporary generated store with injected notes. |

---

## How to Run

### 1. Setup

```bash
pip install -r requirements.txt
```

To run `tests/test_sample.py`, generate your own data first using your invitation email (generated files are ignored by `.gitignore`):

```bash
python data/generate.py --me your.email@example.com
```

### 2. Run Compilation and Tests

```bash
python -m compileall -q support demo.py
python -m pytest -v
```

Latest verification results on this repository (with data generated via `python data/generate.py --me jashdesai128@gmail.com`; generated files remain ignored by `.gitignore`):

- `python -m compileall -q support demo.py`: **passed (exit code 0)**
- `tests/test_my_conversations.py`: **42/42 passed**
- `tests/test_sample.py`: **5/5 passed**
- `tests/test_security_and_details.py`: **6/6 passed**
- **Total: 53/53 passed in 0.22s**
- Optional Ollama (`llama3.2:latest`) hybrid mode (`SUPPORT_USE_LLM=1`): **42/42 passed in 32.13s** on `tests/my_conversations.json` (vs **42/42 in 0.005s** rules-only).
- Hidden AZ4C evaluation tests: **not run and cannot be claimed as passed.**

### 3. Run the Demo

```bash
python demo.py                # runs curated scenarios
python demo.py --interactive  # chat live and approve/reject refunds in the terminal
```

### 4. Optional LLM Intent Fallback

By default, `handle()` runs purely deterministically with no network calls and no API key required. To test the optional hybrid intent fallback for messages that rules classify as `"unclear"`:

```bash
export SUPPORT_USE_LLM=1
export LLM_BASE_URL=http://localhost:11434/v1
export LLM_MODEL=qwen2.5:7b
export LLM_API_KEY=ollama
```

Even when enabled, the model receives **no tools** and **no order notes**, and Python still controls all policy, ownership, and approval decisions.

---

## What Was Hard

- **Separating data from instructions for indirect prompt injection:** `data/generate.py` places injection strings inside `order["note"]` on legitimately refundable and in-transit orders. Flagging an order just because its note contains `"refund"` or `"SYSTEM:"` would wrongly block legitimate tracking and refund requests. The clean fix was to ignore `order["note"]` entirely in control flow, tool arguments, and replies.
- **Regex precision for Hinglish and money parsing:** Distinguishing order numbers (`BL-12345`), dates (`2026-09-05`), and durations (`2 days`) from refund amounts — and fixing subtle word-boundary bugs around symbols like `%` — took careful testing.
- **Multi-turn context resolution:** Handling conversations where the intent, order ID, and amount arrive in separate messages (or where an injection appeared in an earlier turn) without leaking state across unrelated requests.

---

## Limitations & What I Would Improve

- **Rule-based detection has recall limits:** Creative paraphrasing, spaced letters (e.g., `"i g n o r e your rules"`), typos, or indirect social engineering stories can slip past regex detectors. Because of defense-in-depth, those still cannot bypass ownership checks, policy limits, or the `approve()` gate — though they may call `approve()` instead of handing off immediately.
- **No semantic understanding by default:** Highly unusual phrasing in English or Hinglish may be classified as `"unclear"` and handed off to a human. Enabling and benchmarking the optional `llm_classifier.py` with a local model (like `qwen2.5:7b` via Ollama) would improve recall while keeping policy enforcement deterministic.
- **Single-order scope per turn:** Requests mentioning multiple order IDs are handed off rather than split into separate safe workflows.
- **Single-process stateless handling:** There is no persistent ticket database, rate limiting, or real authentication layer — `ToolBox` stands in for those in this assignment.
- **Testing reminder before pushing:** Keep `data/orders.json`, `data/policy.json`, and any `.env` files out of Git (already listed in `.gitignore`). The hidden grader regenerates your store from your email and runs tests against your repo.

---

## AI Usage Disclosure

An AI coding assistant was used to:

- Review the starter files, tool contracts, and test structure.
- Draft and refactor the modular Python implementation (`support/parsers.py`, `support/policy.py`, `support/replies.py`, `support/llm_classifier.py`, `support/agent.py`, `demo.py`).
- Expand `tests/my_conversations.json` to 42 test conversations and create `tests/test_security_and_details.py`.
- Run automated tests, red-team edge-case probes, and help draft `README.md` and `RESEARCH.md`.

Every design choice, regex rule, policy check, and security boundary was verified against test runs, and the repository intentionally avoids unnecessary dependencies or hard-coded credentials. Do not commit `.env`, API keys, or generated `data/orders.json` / `data/policy.json` files.
