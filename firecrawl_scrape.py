"""Обёртка Firecrawl: снять публичную страницу (только публичные данные).

Использование:
    python firecrawl_scrape.py https://example.com [--format markdown]

Если страница защищена антиботом/недоступна публично — помечаем это,
обход защиты не выполняется.
"""
import argparse
import json
import sys

from env_common import get_key, http_post, ScoutError


def scrape(url, fmt="markdown"):
    key = get_key("FIRECRAWL_API_KEY")
    status, body = http_post(
        "https://api.firecrawl.dev/v1/scrape",
        {"url": url, "formats": [fmt]},
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    data = json.loads(body)
    if not data.get("success"):
        return None, data.get("error", "недоступно публично / антибот")
    payload = data.get("data", {}) or {}
    return payload.get(fmt, ""), None


def main():
    p = argparse.ArgumentParser(description="Снять публичную страницу через Firecrawl")
    p.add_argument("url")
    p.add_argument("--format", default="markdown")
    args = p.parse_args()
    try:
        content, err = scrape(args.url, args.format)
    except ScoutError as e:
        print(f"[ОШИБКА] {e}", file=sys.stderr)
        sys.exit(1)
    if err:
        print(f"[НЕДОСТУПНО] {args.url}: {err}", file=sys.stderr)
        sys.exit(2)
    print(content)


if __name__ == "__main__":
    main()
