"""Агент-разведчик: роутер запросов по типу (см. 04_ТЗ, раздел 2.1).

Маршрутизация:
    business → Perplexity
    web      → Firecrawl
    photo    → нативный LLM (Claude читает изображение сам)
    video    → APIFY (метаданные/субтитры), далее LLM

Использование:
    python scout.py --type business "вопрос про нишу/регламент Авито"
    python scout.py --type web "https://публичная-ссылка"
    python scout.py --type photo "путь_или_описание"
    python scout.py --type video "ссылка_на_видео"
"""
import argparse
import sys

from env_common import ScoutError
import perplexity_ask
import firecrawl_scrape


def route(req_type, payload):
    if req_type == "business":
        answer, citations = perplexity_ask.ask(payload)
        out = answer
        if citations:
            out += "\n\n--- Источники ---\n" + "\n".join(
                str(c if isinstance(c, str) else c.get("url", c)) for c in citations
            )
        return out
    if req_type == "web":
        content, err = firecrawl_scrape.scrape(payload)
        if err:
            return f"[НЕДОСТУПНО] {payload}: {err}"
        return content
    if req_type == "photo":
        return (
            "[PHOTO] Фото анализирует сам LLM (Claude) нативно: визуал, хук, текст, "
            "оффер, подача. Передай изображение в чат — Whisper для фото не нужен."
        )
    if req_type == "video":
        return (
            "[VIDEO] Видео: APIFY достаёт метаданные/обложку/описание (план FREE — точечно). "
            "Транскрибация речи (Whisper) пока отложена — см. 03_Брейншторм, развилка 1."
        )
    raise ScoutError(f"Неизвестный тип запроса: {req_type}")


def main():
    p = argparse.ArgumentParser(description="Агент-разведчик (роутер)")
    p.add_argument("--type", required=True, choices=["business", "web", "photo", "video"])
    p.add_argument("payload", help="запрос или URL")
    args = p.parse_args()
    try:
        print(route(args.type, args.payload))
    except ScoutError as e:
        print(f"[ОШИБКА] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
