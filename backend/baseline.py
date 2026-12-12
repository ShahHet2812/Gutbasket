# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
#
# This is the assignment's starter code. Changes, all mechanical:
#   - indentation/formatting restored (the PDF copy lost it);
#   - paths resolved from the repo root so it runs from any working directory;
#   - call_llm plugged into the shared provider adapter (app/services/ai/providers.py);
#   - provider/model/usage_source recorded next to each result so the numbers are traceable.
# The behaviour is unchanged: the whole kb/ folder (raw JSON files, so ids, topics and
# keywords count as prompt tokens too) goes into the system prompt, one LLM call per question.
#
# Run from backend/:  python baseline.py   (writes ./results_baseline.json, like the starter)
# The paired, measured comparison is eval/evaluation.py, which imports answer() from here.
import glob
import json
import time

from app.core.config import REPO_ROOT, get_settings
from app.services.ai.providers import LLMProvider, build_provider


def load_kb():
    text = ""
    for path in sorted(glob.glob(str(REPO_ROOT / "kb" / "*"))):
        text += open(path, encoding="utf-8").read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
"""


def call_llm(system, user, provider: LLMProvider | None = None):
    """Plug in your provider here (Claude, OpenAI, Gemini, Groq...).
    Must return: (answer_text, input_tokens, output_tokens).
    Most provider responses include token usage; use those numbers."""
    provider = provider or build_provider(get_settings())
    response = provider.generate(system, user)
    return response.text, response.input_tokens, response.output_tokens


def answer(question, provider: LLMProvider | None = None):
    provider = provider or build_provider(get_settings())
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question, provider)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
        "provider": provider.name,
        "model": provider.model,
        "usage_source": "provider" if provider.reports_usage else "estimated",
    }


if __name__ == "__main__":
    questions = [
        q.strip() for q in open(REPO_ROOT / "eval" / "questions.txt", encoding="utf-8") if q.strip()
    ]
    provider = build_provider(get_settings())
    results = [answer(q, provider) for q in questions]
    json.dump(
        results, open("results_baseline.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False
    )
    print("done:", len(results), "questions")
