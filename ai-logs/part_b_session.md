# Part B Session Log — Brew Buddy Cost Optimization

## 1. Overview & Architecture
Built a flat-structured cost-optimized customer support assistant (**Brew Buddy**) for Daily Brew using Python, `google-genai` (`gemini-2.5-flash`), `python-dotenv`, and `rank-bm25`.

### Files Created
- `AGENTS.md`: Project guardrails (flat folder layout with only `kb/` and `ai-logs/`, immutable `baseline.py` function names/return keys, mandatory `kb-003` medical safety, `.env` API key loading).
- `.gitignore`, `.env.example`, `requirements.txt`: Repo config and dependencies (`google-genai`, `python-dotenv`, `rank-bm25`).
- `kb/kb-001.txt` – `kb/kb-015.txt`:
  - `kb-001` to `kb-005`: Given core entries (`storage`, `brewing`, `health-safety`, `orders`, `caffeine`).
  - `kb-006` to `kb-015`: Daily Brew catalog, pricing (₹399 beans), `BREW15` promo (15% off on ₹799+, once per customer), returns policy (damaged/leaking/wrong items only), instant coffee prep, shipping tiers, brewing ratios, ingredients/allergens, refunds/cancellations, and support hours.
- `baseline.py`: Baseline implementation sending the full `kb/` contents on every request via `gemini-2.5-flash`, exposing `load_kb()`, `call_llm(system, user)`, and `answer(question)`.
- `questions.txt` & `expected.md`: 15-question evaluation set and matching 15-line expected-answer rubric created before optimization.
- `chatbot.py`: Optimized assistant preserving `answer(question)` keys plus `"path"` (`"rule"`, `"cache"`, or `"llm"`), alongside `clear_cache()`.
- `compare.py`: Fair cold-cache benchmark script that clears `cache.json`, runs `chatbot.answer` on `questions.txt` into `results_optimized.json`, and compares `results_baseline.json` vs `results_optimized.json` for both overall 15-question averages and LLM-only averages.
- `regions.json`: Multi-region config for India (`IN`, `INR`) and Dubai/UAE (`AE`, `AED`) using targeted `kb_overrides` (`kb-004`, `kb-006`, `kb-007`, `kb-010`, `kb-015`) while inheriting shared rules from `kb/`.

## 2. Prompts & Routing Pipeline

### System Prompt (`baseline.py`, reused in `chatbot.py`)
```text
You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
```

### Decision Order in `chatbot.py`
1. **Medical safety check first (`is_medical_question`)**: Checks pregnancy, heart/cardiac conditions, doctor, and medication/medicine/prescription patterns. Marks `is_medical = True` so rule shortcuts are skipped and `kb-003` is always force-included in the top-3 KB subset sent to Gemini.
2. **Off-topic shortcut (`"rule"`, 0 tokens)**: Word-boundary patterns for unrelated topics (e.g., IPL, cricket, weather, movies, politics) return `OFF_TOPIC_REPLY` without calling Gemini.
3. **Order-status shortcut (`"rule"`, 0 tokens)**: Matches order IDs (e.g., `DB10231`), tracking queries, non-arrival reports, and late-order complaints to return `ORDER_HANDOVER_REPLY` without calling Gemini.
4. **Normalized cache (`"cache"`, 0 tokens)**: `normalize_question()` lowercases, replaces punctuation with spaces, and collapses extra whitespace before checking `cache.json`.
5. **Top-3 BM25 + Hinglish map (`"llm"`)**: Expands Hinglish terms (`kitne din` -> `days`, `chalega` -> `last`, `banate` -> `make`, `ghar` -> `home`) for `BM25Okapi` scoring over `kb/` and sends only the top 3 matching entries to `baseline.call_llm()`.

## 3. Cost Formula Used in `compare.py`
Using Gemini 2.5 Flash standard paid API pricing (`$0.30 / 1M` input tokens, `$2.50 / 1M` output tokens) and `1 USD = ₹85.00`:

```text
Cost per 1,000 Q (INR) = ((avg_input_tokens * 0.30 / 1_000_000) + (avg_output_tokens * 2.50 / 1_000_000)) * 1000 * 85.0
```

## 4. Edge Cases & Fixes Addressed
- **Medical safety bypass prevention**: Running `is_medical_question()` first ensures medical queries mentioning orders or off-topic words never hit 0-token shortcuts and always force-include `kb-003` in `retrieve_top_kb()`.
- **General delivery vs order tracking false positives**: `ORDER_STATUS_PATTERNS` targets personal order tracking/delays/IDs so general queries like `"How long does delivery take to Bangalore?"` pass through to BM25 + KB retrieval instead of falsely triggering order handover.
- **Hinglish retrieval coverage**: Expanding Hinglish phrases/words into English equivalents prior to BM25 tokenization prevents zero-match fallback on Hinglish questions (`"cold brew kitne din chalega?"`, `"cold brew ghar pe kaise banate hain?"`).
- **Windows UTF-8 encoding & lazy client init**: Explicit `encoding="utf-8"` prevents `UnicodeEncodeError` on `₹` and `°C` characters in Windows file writes, and initializing `genai.Client(api_key=...)` inside `call_llm()` prevents import-time crashes when `GEMINI_API_KEY` is not loaded yet.
- **Fair benchmarking**: `compare.py` calls `chatbot.clear_cache()` before running `questions.txt` and reports both overall averages and LLM-only averages so 0-token rule hits do not mask per-call LLM token reductions.
