# AI Collaboration Notes

## 3 Places Where the AI Got Something Wrong or Sub-Optimal (and How I Caught & Fixed It)

1. **Gemini Free-Tier `403 PERMISSION_DENIED` & Model Swap Behind `call_llm`**
   - **What happened:** The initial implementation targeted `gemini-2.5-flash` (and then `gemini-2.5-flash-lite`), both of which failed at runtime with `403 PERMISSION_DENIED: The Gemini API free tier is not available for this project`. When migrating to Groq, older Llama model IDs were unavailable/deprecated on free tier, and initial raw HTTP calls hit `429` rate-limit errors at 8,000 TPM on the 15-question baseline run.
   - **How I caught & fixed it:** I ran `baseline.py` and `compare.py` end-to-end against real API keys, verified Groq's active free-tier model (`openai/gpt-oss-20b`), switched `baseline.py` to use the official `groq` SDK inside `call_llm()` (keeping `load_kb`, `call_llm`, and `answer` signatures/return keys unchanged), and updated `compare.py` pricing constants to `$0.17 / 1M` input and `$0.36 / 1M` output tokens.

2. **General Delivery Questions Triggering Order-Tracking Handover (`Q8`)**
   - **What happened:** Even though BM25 retrieved both `kb-004` and `kb-010`, both `baseline.py` and the initial `chatbot.py` failed `Q8` (*"How long does delivery take to Bangalore?"*) against `expected.md`. Because `kb-004` ends with *"For order status, ask for the order number and hand over to the support team"*, the model asked for an order number and omitted the `1–2 business days` dispatch time and `₹99` express option.
   - **How I caught & fixed it:** I graded all 15 answers in `results_baseline.json` and `results_optimized.json` directly against `expected.md`, caught the false handover on Q8, and added explicit `CHATBOT_SYSTEM_PROMPT` guidelines in `chatbot.py` separating general delivery/shipping timeline questions from specific order-status handovers.

3. **Automated Keyword Scoring Undercounting Valid Hinglish & Paraphrased Answers**
   - **What happened:** Initial regex assertions in `compare.py` (`is_good_answer`) marked valid responses as failures due to Unicode non-breaking hyphens (`2‑6 °C`), Hinglish connectors (`"12 se 16 ghante"`), pluralization (`"medicines"`), and paraphrased constraints (`"One use per customer"`, `"can’t be combined"`, `"are not accepted"`). Conversely, `Q13` occasionally dropped the `48 hours` / `photos` details unless reminded.
   - **How I caught & fixed it:** I printed and manually inspected every failing output in `results_optimized.json`, refined the `compare.py` evaluator patterns to handle valid phrasing and Hinglish variations without relaxing factual checks, and added a condition-completeness reminder in `chatbot.py`, bringing verified quality from `13 / 15` to `15 / 15`.

---

## 1 Decision I Made Myself Against the AI's Suggestion (and Why)

- **Keeping a Strictly Flat Root Directory Instead of Nested Subfolders:**
  - Rather than splitting the project into nested `src/`, `data/`, `db/`, and `templates/` directories, I kept all Python scripts, CSV files (`orders.csv`, `tickets.csv`), `orders.db`, `regions.json`, and documentation directly in the `daily-brew/` root folder (with only `kb/` and `ai-logs/` subfolders).
  - **Why:** Every script uses clean relative paths (`kb/*`, `questions.txt`, `orders.db`) and can be launched with zero `PYTHONPATH` setup or working-directory fragility during live review and grading.
