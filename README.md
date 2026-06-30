# Разведчик — ИИ-агент для Авито (замки, СКУД, контроль доступа)

Интеллектуальный агент с **Function Calling**: LLM сам выбирает инструменты под запрос.
Канал — Telegram-бот. Помогает делать объявления, анализировать конкурентов и ключи,
вести ежедневную разведку.

> Зависимостей нет — только стандартная библиотека Python 3. Все ключи читаются из
> переменных окружения. Секретов в коде нет.

## Состав

| Файл | Назначение |
|---|---|
| `env_common.py` | чтение ключей из env, HTTP-хелперы, ошибки |
| `perplexity_ask.py` | Perplexity: факты, ниша, регламенты |
| `firecrawl_scrape.py` | Firecrawl: парсинг публичных страниц |
| `apify_run.py` | APIFY: парсинг видео/соцсетей |
| `openrouter_agent.py` | FC-агент: LLM сам вызывает инструменты (`perplexity_search`, `firecrawl_scrape`, `apify_run`, `osint_lookup`) |
| `scout.py` | простой роутер по типу запроса (CLI) |
| `telegram_bot.py` | Telegram-бот (long polling), доступ только владельцу |
| `daily_report.py` | ежедневная разведка топ-10: Firecrawl-diff + OSINT + LLM-дайджест |
| `run_daily_report.py` | авто-запуск отчёта + отправка дайджеста в Telegram |

## Инструменты агента (Function Calling)

- `perplexity_search(query)` — факты, тренды, регламенты Авито
- `firecrawl_scrape(url)` — публичная страница конкурента
- `apify_run(actor, input)` — парсинг видео/соцсетей
- `osint_lookup(target)` — открытая разведка по публичным бизнес-данным (без персональных данных)

## Запуск

1. Скопируй `.env.example` → `.env` и заполни ключи (или экспортируй переменные окружения).
2. Бот: `python telegram_bot.py`
3. Разовый запрос агента: `python openrouter_agent.py "вопрос"`
4. Ежедневная разведка: `python run_daily_report.py`

## Переменные окружения

См. `.env.example`: `OPENROUTER_API_KEY`, `PERPLEXITY_API_KEY`, `FIRECRAWL_API_KEY`,
`APIFY_TOKEN`, `TELEGRAM_BOT_TOKEN`, `ALLOWED_CHAT_ID`, `OPENROUTER_MODEL` (опц.).

## Безопасность

- Ключи — только в окружении, не в коде и не в гите (`.gitignore`).
- Бот отвечает только владельцу (`ALLOWED_CHAT_ID`).
- Аналитика — только публичные данные, без персональных данных и без обхода защит.
