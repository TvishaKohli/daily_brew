import glob
import json
import os
import re
import time
from rank_bm25 import BM25Okapi
from baseline import SYSTEM_PROMPT, call_llm

CHATBOT_SYSTEM_PROMPT = (
    SYSTEM_PROMPT
    + "\n\nADDITIONAL GUIDELINES:\n"
    + "- Include all key conditions, limits, time windows, and required details (such as 48-hour window, order number, and photos for returns) from the matched knowledge base entries.\n"
    + "- For medical questions (pregnancy, heart conditions, medications), always follow kb-003: state that Daily Brew products are food (not medicine), give no medical advice, and advise consulting a doctor.\n"
    + "- For general delivery or shipping timeline questions (when the user is not asking about a specific order), mention how soon orders ship, standard delivery time, and express options from the knowledge base, and do NOT ask for an order number or hand over to support.\n"
    + "- When a question is in Hinglish (Hindi written in Latin script), reply clearly in Hinglish or simple English/Hinglish."
)

CACHE_FILE = "cache.json"

MEDICAL_PATTERNS = [
    r"\bpregnan\w*\b",
    r"\bheart\b",
    r"\bcardiac\b",
    r"\bdoctor\w*\b",
    r"\bmedication\w*\b",
    r"\bmedicine\w*\b",
    r"\bprescript\w*\b",
]

OFF_TOPIC_PATTERNS = [
    r"\bipl\b",
    r"\bcricket\b",
    r"\bworld\s*cup\b",
    r"\bfootball\b",
    r"\bsoccer\b",
    r"\bweather\b",
    r"\bstock\s*market\b",
    r"\bbitcoin\b",
    r"\bcrypto\b",
    r"\bmovie\w*\b",
    r"\bbollywood\b",
    r"\belection\w*\b",
    r"\bprime\s*minister\b",
    r"\bpresident\b",
]

ORDER_STATUS_PATTERNS = [
    r"\bdb\d{3,}\b",
    r"\bwhere(?:'s|s|\s+is)\s+my\s+order\b",
    r"\border\s+status\b",
    r"\bstatus\s+of\s+my\s+order\b",
    r"\btrack(?:ing)?\b",
    r"\b(?:not|never|hasn't|has\s+not|didn't|did\s+not)\s+arrived\b",
    r"\bnot\s+delivered\b",
    r"\b(?:my\s+)?order\s+is\s+(?:way\s+too\s+)?late\b",
]

HINGLISH_MAP = {
    "kitne din": "days",
    "chalega": "last",
    "banate": "make",
    "ghar": "home",
}

OFF_TOPIC_REPLY = (
    "I'm Brew Buddy, Daily Brew's coffee assistant, so I can only help with "
    "Daily Brew products, brewing, storage, pricing, promos, orders, and support. "
    "How can I help with your Daily Brew coffee today?"
)

ORDER_HANDOVER_REPLY = (
    "I'm sorry for the trouble—I can connect you with our support team to check "
    "on your order right away. Please share your order number (for example, DB10231), "
    "and our support team (support@dailybrew.in, Mon-Sat 9:00 AM - 6:00 PM IST) "
    "will take care of it."
)


def _matches_any(text, patterns):
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in patterns)


def is_medical_question(question):
    return _matches_any(question, MEDICAL_PATTERNS)


def is_off_topic_question(question):
    return _matches_any(question, OFF_TOPIC_PATTERNS)


def is_order_status_question(question):
    return _matches_any(question, ORDER_STATUS_PATTERNS)


def normalize_question(question):
    text = question.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_cache(cache_file=CACHE_FILE):
    if not os.path.exists(cache_file):
        return {}
    try:
        with open(cache_file, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache, cache_file=CACHE_FILE):
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


def clear_cache(cache_file=CACHE_FILE):
    if os.path.exists(cache_file):
        os.remove(cache_file)


def _tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _expand_hinglish(question):
    q_lower = question.lower()
    extra_terms = [
        eng for src, eng in HINGLISH_MAP.items() if re.search(rf"\b{re.escape(src)}\b", q_lower)
    ]
    if not extra_terms:
        return q_lower
    return f"{q_lower} {' '.join(extra_terms)}"


def load_kb_docs():
    docs = []
    for path in sorted(glob.glob("kb/*")):
        with open(path, encoding="utf-8") as f:
            content = f.read().strip()
        docs.append({"path": path, "text": content, "tokens": _tokenize(content)})
    return docs


def retrieve_top_kb(question, is_medical=False, top_k=3):
    docs = load_kb_docs()
    if not docs:
        return ""

    corpus = [doc["tokens"] for doc in docs]
    bm25 = BM25Okapi(corpus)
    query_tokens = _tokenize(_expand_hinglish(question))
    scores = bm25.get_scores(query_tokens)

    ranked_indices = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)

    selected = []
    if is_medical:
        medical_idx = next(
            (i for i, doc in enumerate(docs) if "kb-003" in doc["path"] or "id: kb-003" in doc["text"]),
            None,
        )
        if medical_idx is not None:
            selected.append(docs[medical_idx]["text"])

    for idx in ranked_indices:
        if len(selected) >= top_k:
            break
        doc_text = docs[idx]["text"]
        if doc_text not in selected:
            selected.append(doc_text)

    return "\n\n".join(selected)


def _make_result(question, answer_text, input_tokens, output_tokens, start_time, path):
    return {
        "question": question,
        "answer": answer_text,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_s": round(time.time() - start_time, 2),
        "path": path,
    }


def answer(question):
    start = time.time()

    # 1. Medical safety check first so kb-003 is always included and never bypassed.
    is_medical = is_medical_question(question)

    # 2. Off-topic shortcut (0 tokens) — skipped for medical questions.
    if not is_medical and is_off_topic_question(question):
        return _make_result(question, OFF_TOPIC_REPLY, 0, 0, start, "rule")

    # 3. Order-status shortcut (0 tokens) — skipped for medical questions and general shipping queries.
    if not is_medical and is_order_status_question(question):
        return _make_result(question, ORDER_HANDOVER_REPLY, 0, 0, start, "rule")

    # 4. Cache check (0 tokens).
    norm_q = normalize_question(question)
    cache = load_cache()
    if norm_q in cache:
        return _make_result(question, cache[norm_q], 0, 0, start, "cache")

    # 5. Top-3 BM25 search (with Hinglish map & forced kb-003 if medical) + LLM.
    kb_subset = retrieve_top_kb(question, is_medical=is_medical, top_k=3)
    text, tok_in, tok_out = call_llm(CHATBOT_SYSTEM_PROMPT.format(kb=kb_subset), question)

    cache[norm_q] = text
    save_cache(cache)

    return _make_result(question, text, tok_in, tok_out, start, "llm")


if __name__ == "__main__":
    print("Brew Buddy Live Chat (type 'exit' or 'quit' to stop)")
    while True:
        try:
            user_question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break
        if not user_question:
            continue
        if user_question.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        res = answer(user_question)
        total_tokens = res["input_tokens"] + res["output_tokens"]
        print(f"\nBrew Buddy: {res['answer']}")
        print(
            f"[path={res['path']} | input_tokens={res['input_tokens']} | "
            f"output_tokens={res['output_tokens']} | total_tokens={total_tokens} | "
            f"latency={res['latency_s']}s]"
        )
