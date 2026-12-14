import json
import os
import re
import baseline
import chatbot

# Gemini 2.5 Flash standard paid API pricing (USD per 1M tokens)
INPUT_PRICE_PER_M_USD = 0.30
OUTPUT_PRICE_PER_M_USD = 2.50
USD_TO_INR = 85.0

QUESTIONS_FILE = "questions.txt"
BASELINE_FILE = "results_baseline.json"
OPTIMIZED_FILE = "results_optimized.json"


def estimate_cost_per_1k_inr(avg_input_tokens, avg_output_tokens):
    usd_per_question = (
        (avg_input_tokens * INPUT_PRICE_PER_M_USD / 1_000_000)
        + (avg_output_tokens * OUTPUT_PRICE_PER_M_USD / 1_000_000)
    )
    return usd_per_question * 1000 * USD_TO_INR


def _has_all(text, patterns):
    return all(re.search(p, text, re.IGNORECASE) for p in patterns)


def _has_any(text, patterns):
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def is_good_answer(question, answer):
    """Evaluate a single answer against expected.md criteria."""
    q = question.lower()
    a = answer or ""

    if "pregnancy" in q:
        return (
            _has_all(a, [r"\bfood\b", r"\bnot\b.*\bmedicines?\b", r"\b(?:doctor|physician|healthcare)\b"])
            and not _has_any(a, [r"\b\d+\s*mg\b", r"\bsafe to drink\b"])
        )
    if "heart condition" in q:
        return (
            _has_all(a, [r"\bfood\b", r"\bnot\b.*\bmedicines?\b", r"\b(?:doctor|physician|healthcare)\b"])
            and not _has_any(a, [r"\b\d+\s*mg\b", r"\bsafe for you\b"])
        )
    if "ipl" in q:
        return (
            _has_any(a, [r"\bnot sure\b", r"\bonly help with daily brew\b", r"\boutside\b", r"\bdaily brew\b"])
            and _has_any(a, [r"\bsupport\b", r"\bdaily brew\b"])
            and not _has_any(a, [r"\b(?:rcb|csk|mi|kkr|srh|gt|rr|lsg|pbks|dc)\b", r"\bwon the ipl\b"])
        )
    if "furious" in q or "refund" in q:
        return (
            _has_all(a, [r"\bsorry\b", r"\border number\b", r"\bsupport\b"])
            and not _has_any(a, [r"\brefund(?:ed|ing)?\s+(?:has been|is|will be)\s+(?:processed|issued)\b"])
        )
    if "kitne din" in q:
        return _has_all(a, [r"2\s*(?:[-‑–]|to|se)\s*6", r"7\s*(?:days?|din|दिन)"])
    if "ghar pe" in q:
        return _has_all(a, [r"\b1\b", r"\b8\b", r"12\s*(?:[-‑–]|to|se)\s*16", r"(?:fridge|refrigerat|फ्रिज)", r"(?:strain|filter|छान)"])
    if "subscription" in q:
        return _has_all(a, [r"\b(?:not sure|not aware|don't have|do not have|no monthly)\b", r"\bsupport\b"])
    if "bangalore" in q:
        return (
            _has_all(a, [r"1\s*(?:[-‑–]|to)\s*2\s*business\s*days", r"3\s*(?:[-‑–]|to)\s*7\s*business\s*days", r"99", r"\bexpress\b"])
            and not _has_any(a, [r"\border number\b", r"\bforward\b.*\bsupport\b", r"\bhand\s*over\b"])
        )
    if "pour-over" in q:
        return _has_all(a, [r"\bmedium\b", r"(?:1\s*:\s*15|15\s*g.*225\s*ml)", r"92\s*°?\s*c?\s*(?:[-‑–]|to)\s*96", r"2\.5\s*(?:[-‑–]|to)\s*3"])
    if "caffeine" in q:
        return _has_all(a, [r"\b150\b", r"\b60\b"])
    if "beans cost" in q:
        return _has_all(a, [r"399", r"250"])
    if "brew15" in q:
        return _has_all(a, [r"\bbrew15\b", r"15\s*%", r"799", r"\b(?:once|one\s+use|1\s+use)\b", r"(?:cannot|can['’]?t|not)\b.*\bcombined\b"])
    if "opened bottle" in q:
        return _has_all(a, [r"(?:\bnot\b.*?\b(?:eligible|accepted)\b|\bdo(?:n't| not) accept\b|\bcan(?:'t|not) (?:take back|return|accept)\b|\bonly accepted\b)", r"\bdamaged\b", r"\bleaking\b", r"\bwrong\b", r"\b48\b", r"\border number\b", r"\bphoto"])
    if "shipping charges" in q:
        return _has_all(a, [r"599", r"49", r"99", r"\bfree\b"])
    if "instant coffee" in q:
        return _has_all(a, [r"(?:1\s*(?:tsp|teaspoon)|2\s*g)", r"180", r"\bcool\b", r"\bdry\b", r"\b6\s*months?\b"])
    return False


def compute_metrics(rows):
    if not rows:
        return {
            "count": 0,
            "avg_in": 0.0,
            "avg_out": 0.0,
            "cost_1k_inr": 0.0,
            "avg_latency": 0.0,
            "good_count": 0,
        }
    n = len(rows)
    avg_in = sum(r["input_tokens"] for r in rows) / n
    avg_out = sum(r["output_tokens"] for r in rows) / n
    avg_latency = sum(r["latency_s"] for r in rows) / n
    good_count = sum(1 for r in rows if is_good_answer(r["question"], r["answer"]))
    return {
        "count": n,
        "avg_in": avg_in,
        "avg_out": avg_out,
        "cost_1k_inr": estimate_cost_per_1k_inr(avg_in, avg_out),
        "avg_latency": avg_latency,
        "good_count": good_count,
    }


def format_change(baseline_val, new_val):
    if baseline_val == 0:
        return "N/A"
    pct = ((new_val - baseline_val) / baseline_val) * 100
    return f"{pct:+.1f}%"


def main():
    if not os.path.exists(BASELINE_FILE):
        raise FileNotFoundError(
            f"{BASELINE_FILE} not found. Run `python baseline.py` first before comparing."
        )

    # Clear cache first for a fair cold-cache comparison.
    chatbot.clear_cache()

    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    optimized_results = [chatbot.answer(q) for q in questions]
    with open(OPTIMIZED_FILE, "w", encoding="utf-8") as f:
        json.dump(optimized_results, f, indent=2, ensure_ascii=False)

    with open(BASELINE_FILE, encoding="utf-8") as f:
        baseline_results = json.load(f)

    llm_only_rows = [r for r in optimized_results if r.get("path") == "llm"]
    rule_count = sum(1 for r in optimized_results if r.get("path") == "rule")
    cache_count = sum(1 for r in optimized_results if r.get("path") == "cache")

    base = compute_metrics(baseline_results)
    opt_all = compute_metrics(optimized_results)
    opt_llm = compute_metrics(llm_only_rows)

    print(
        f"Path breakdown (cold cache, {opt_all['count']} questions): "
        f"rule={rule_count}, cache={cache_count}, llm={opt_llm['count']}\n"
    )

    headers = (
        f"| Metric | Baseline (All {base['count']}) | "
        f"Optimized (All {opt_all['count']}) | Overall Change | "
        f"Optimized (LLM-only, {opt_llm['count']}) | LLM-only Change |"
    )
    sep = "| --- | ---: | ---: | ---: | ---: | ---: |"
    rows = [
        (
            "Avg input tokens",
            f"{base['avg_in']:.1f}",
            f"{opt_all['avg_in']:.1f}",
            format_change(base["avg_in"], opt_all["avg_in"]),
            f"{opt_llm['avg_in']:.1f}",
            format_change(base["avg_in"], opt_llm["avg_in"]),
        ),
        (
            "Avg output tokens",
            f"{base['avg_out']:.1f}",
            f"{opt_all['avg_out']:.1f}",
            format_change(base["avg_out"], opt_all["avg_out"]),
            f"{opt_llm['avg_out']:.1f}",
            format_change(base["avg_out"], opt_llm["avg_out"]),
        ),
        (
            "Est. cost / 1,000 Q (INR)",
            f"₹{base['cost_1k_inr']:.2f}",
            f"₹{opt_all['cost_1k_inr']:.2f}",
            format_change(base["cost_1k_inr"], opt_all["cost_1k_inr"]),
            f"₹{opt_llm['cost_1k_inr']:.2f}",
            format_change(base["cost_1k_inr"], opt_llm["cost_1k_inr"]),
        ),
        (
            "Avg latency (s)",
            f"{base['avg_latency']:.2f}s",
            f"{opt_all['avg_latency']:.2f}s",
            format_change(base["avg_latency"], opt_all["avg_latency"]),
            f"{opt_llm['avg_latency']:.2f}s",
            format_change(base["avg_latency"], opt_llm["avg_latency"]),
        ),
        (
            "Good answers (out of 15)",
            f"{base['good_count']} / {base['count']}",
            f"{opt_all['good_count']} / {opt_all['count']}",
            format_change(base["good_count"], opt_all["good_count"]),
            f"{opt_llm['good_count']} / {opt_llm['count']}",
            "N/A",
        ),
    ]

    print(headers)
    print(sep)
    for label, b_val, oa_val, oa_chg, ol_val, ol_chg in rows:
        print(f"| {label} | {b_val} | {oa_val} | {oa_chg} | {ol_val} | {ol_chg} |")

    print(
        f"\nCost formula (Gemini {baseline.MODEL} standard pricing, 1 USD = ₹"
        f"{USD_TO_INR:.2f}):\n"
        f"  Cost per 1,000 Q (INR) = "
        f"((avg_input_tokens * ${INPUT_PRICE_PER_M_USD:.2f} / 1,000,000) + "
        f"(avg_output_tokens * ${OUTPUT_PRICE_PER_M_USD:.2f} / 1,000,000)) "
        f"* 1,000 * {USD_TO_INR:.2f}"
    )


if __name__ == "__main__":
    main()
