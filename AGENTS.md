# Project Instructions: Daily Brew Assignment

## Directory & Architecture Rules
- Keep folder structure flat in `daily-brew/` (only `kb/` and `ai-logs/` subfolders; do not create `src/`, `data/`, or `templates/` subfolders).
- Keep business logic separate from UI: `support_backend.py` holds all SQLite queries, flagging, and reply templates; `support_tool.py` is a thin Flask layer.
- Never change function names or return keys in `baseline.py` (`load_kb`, `call_llm`, `answer`).
- Keep `chatbot.answer(question)` and `chatbot.clear_cache()` signatures and return structure unchanged.

## Environment & Security
- Read `GEMINI_API_KEY` from `.env` (never hardcode API keys or write real keys to `.env.example`, `README.md`, or any tracked file).
- Ensure `.env`, `.venv/`, `__pycache__/`, and `cache.json` remain listed in `.gitignore`.

## Safety & Data Conventions
- Medical questions (pregnancy, heart conditions, medications) must always follow `kb-003`: state Daily Brew products are food (not medicine), advise consulting a doctor, and never give medical advice.
- General shipping/delivery questions must not ask for an order number or trigger order-tracking handover.
- Part C seed rows (`DB10231`–`DB10234` in `orders.csv`, `T501`–`T502` in `tickets.csv`) must be preserved verbatim, and delay checks use `REFERENCE_DATE = "2026-11-26T23:59:59"`.
- SQLite `orders.db` must maintain B-tree indexes on `orders(customer_phone)`, `orders(order_id)`, `orders(awb)`, and `tickets(customer_phone)`.

## Exact Run Commands
- Part B baseline: `.venv\Scripts\python.exe baseline.py` (or `python baseline.py`)
- Part B comparison: `.venv\Scripts\python.exe compare.py`
- Part B live chat: `.venv\Scripts\python.exe chatbot.py`
- Part C data generation: `.venv\Scripts\python.exe generate_data.py`
- Part C backend CLI check: `.venv\Scripts\python.exe support_backend.py`
- Part C Flask support tool: `.venv\Scripts\python.exe support_tool.py` (opens at `http://127.0.0.1:5000`)
