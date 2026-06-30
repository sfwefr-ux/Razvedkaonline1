"""Обёртка Perplexity: бизнес-вопросы, факты, регламенты Авито.

Использование:
    python perplexity_ask.py "Какие требования Авито к объявлениям услуг?" [--model sonar]
"""
import argparse
import json
import sys

from env_common import get_key, http_post, ScoutError


def ask(question, model="sonar", system=None):
    key = get_key("PERPLEXITY_API_KEY")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": question})
    status, body = http_post(
        "https://api.perplexity.ai/chat/completions",
        {
            "model": model,
            "messages": messages,
        },
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    data = json.loads(body)
    choice = (data.get("choices") or [{}])[0]
    answer = (choice.get("message") or {}).get("content", "")
    citations = data.get("citations") or data.get("search_results") or []
    return answer, citations


def main():
    p = argparse.ArgumentParser(description="Вопрос к Perplexity")
    p.add_argument("question", help="Текст запроса")
    p.add_argument("--model", default="sonar")
    args = p.parse_args()
    try:
        answer, citations = ask(args.question, args.model)
    except ScoutError as e:
        print(f"[ОШИБКА] {e}", file=sys.stderr)
        sys.exit(1)
    print(answer)
    if citations:
        print("\n--- Источники ---")
        for i, c in enumerate(citations, 1):
            url = c if isinstance(c, str) else c.get("url", c)
            print(f"{i}. {url}")


if __name__ == "__main__":
    main()
