import glob
import json
import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

MODEL = "gemini-3.5-flash-lite"


def load_kb():
    text = ""
    for path in sorted(glob.glob("kb/*")):
        with open(path, encoding="utf-8") as f:
            text += f.read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}"""


def _get_gemini_api_key():
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key:
        return api_key
    fallback_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if fallback_key and not fallback_key.startswith("gsk_"):
        return fallback_key
    raise ValueError("GEMINI_API_KEY is not set. Add GEMINI_API_KEY to your .env file.")


def call_llm(system, user):
    api_key = _get_gemini_api_key()
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=user,
        config=types.GenerateContentConfig(
            system_instruction=system,
        ),
    )
    answer_text = (response.text or "").strip()
    usage = response.usage_metadata
    input_tokens = (getattr(usage, "prompt_token_count", 0) or 0) if usage else 0
    output_tokens = (getattr(usage, "candidates_token_count", 0) or 0) if usage else 0
    return answer_text, input_tokens, output_tokens


def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    with open("questions.txt", encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]
    results = [answer(q) for q in questions]
    with open("results_baseline.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
