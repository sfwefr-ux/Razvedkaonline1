"""Telegram-бот «Разведчик»: канал к агентам из любого места.

Команды:
    /start, /help       — помощь
    /ask <вопрос>       — бизнес-вопрос / регламент Авито (Perplexity)
    /web <url>          — разбор публичной страницы конкурента (Firecrawl)
    /report             — ежедневный отчёт (в разработке)
    просто текст        — то же, что /ask

Безопасность:
    - токен из env TELEGRAM_BOT_TOKEN (в код не пишем);
    - доступ ограничен владельцем через env ALLOWED_CHAT_ID;
      если он не задан, бот печатает chat_id в консоль, чтобы его зафиксировать
      (иначе любой посторонний сможет тратить API-кредиты).

Зависимостей нет — Telegram Bot API через urllib (long polling).
Запуск:  python telegram_bot.py
"""
import os
import sys
import json
import time
import datetime
import urllib.parse

from env_common import get_key, http_get, http_post, ScoutError
import perplexity_ask
import firecrawl_scrape
import openrouter_agent
import daily_report

TG_LIMIT = 4000  # запас под лимит Telegram 4096
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot.log")


def log(msg):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} | {msg}"
    print(line)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def api(method, token, params=None):
    base = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        status, body = http_post(base, params, {"Content-Type": "application/json"})
    else:
        status, body = http_get(base)
    return json.loads(body)


def send(token, chat_id, text):
    for i in range(0, len(text) or 1, TG_LIMIT):
        chunk = text[i:i + TG_LIMIT] or " "
        api("sendMessage", token, {"chat_id": chat_id, "text": chunk})


def allowed(chat_id):
    want = os.environ.get("ALLOWED_CHAT_ID")
    if not want:
        print(f"[ВНИМАНИЕ] ALLOWED_CHAT_ID не задан. Твой chat_id: {chat_id}. "
              f"Задай его в env, чтобы закрыть бота от посторонних.")
        return True
    return str(chat_id) == str(want)


def handle(token, msg):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not allowed(chat_id):
        send(token, chat_id, "Доступ ограничен.")
        return
    if not text:
        return

    if text in ("/start", "/help", "/id"):
        send(token, chat_id,
             "🕵️ Разведчик на связи. Работаю интеллектуально (Function Calling): "
             "сам понимаю запрос и сам решаю, какой инструмент вызвать.\n\n"
             "Просто напиши, что нужно: вопрос про нишу/конкурентов/Авито, "
             "ссылку на разбор, OSINT по конкуренту, идею объявления — разберусь сам.\n"
             "Инструменты: поиск фактов, разбор страниц, OSINT, парсинг видео.\n"
             "/web <url> — быстрый разбор страницы\n"
             "/report — ежедневный отчёт (скоро)\n\n"
             f"Твой chat_id: {chat_id}")
        return

    if text.startswith("/status"):
        send(token, chat_id,
             "🟢 Разведчик в строю.\n"
             "Инструменты: поиск (Perplexity), разбор страниц (Firecrawl), "
             "OSINT по конкурентам, парсинг видео (APIFY).\n"
             "Команды: /web <url>, /report (разведка топ-10), или просто напиши запрос.")
        return

    if text.startswith("/web"):
        url = text[4:].strip()
        if not url:
            send(token, chat_id, "Дай ссылку: /web https://...")
            return
        send(token, chat_id, "Снимаю страницу…")
        try:
            content, err = firecrawl_scrape.scrape(url)
        except ScoutError as e:
            send(token, chat_id, f"Ошибка: {e}")
            return
        send(token, chat_id, f"[НЕДОСТУПНО] {err}" if err else content[:TG_LIMIT])
        return

    if text.startswith("/report"):
        send(token, chat_id, "🛰 Запускаю ежедневную разведку топ-10 конкурентов (Firecrawl + OSINT). Это займёт пару минут…")
        try:
            path, digest = daily_report.generate(
                progress=lambda m: send(token, chat_id, m)
            )
        except ScoutError as e:
            send(token, chat_id, f"Ошибка отчёта: {e}")
            return
        send(token, chat_id, "📋 ДАЙДЖЕСТ РАЗВЕДКИ:\n\n" + (digest or "(пусто)")[:3500])
        send(token, chat_id, f"Полный отчёт сохранён: {os.path.basename(path)}")
        return

    # Интеллектуальный режим (Function Calling): агент сам выбирает инструменты
    query = text[4:].strip() if text.startswith("/ask") else text
    send(token, chat_id, "🕵️ Разведчик думает…")
    try:
        answer = openrouter_agent.run(
            query, progress=lambda m: send(token, chat_id, m)
        )
    except ScoutError as e:
        send(token, chat_id, f"Ошибка: {e}")
        return
    send(token, chat_id, (answer or "(пустой ответ)")[:TG_LIMIT])


def main():
    try:
        token = get_key("TELEGRAM_BOT_TOKEN")
    except ScoutError as e:
        print(f"[ОШИБКА] {e}", file=sys.stderr)
        print("Получи токен у @BotFather (/newbot) и задай env TELEGRAM_BOT_TOKEN.", file=sys.stderr)
        sys.exit(1)

    me = api("getMe", token)
    if not me.get("ok"):
        log(f"[ОШИБКА] Токен не принят: {me}")
        sys.exit(1)
    log(f"Бот запущен: @{me['result'].get('username')}. Жду сообщения…")

    offset = None
    while True:
        try:
            params = {"timeout": 30}
            if offset:
                params["offset"] = offset
            resp = api("getUpdates", token, params)
            for upd in resp.get("result", []):
                offset = upd["update_id"] + 1
                if "message" in upd:
                    handle(token, upd["message"])
        except ScoutError as e:
            log(f"[сеть] {e}")
            time.sleep(5)
        except KeyboardInterrupt:
            log("Остановлен.")
            break
        except Exception as e:
            log(f"[ошибка цикла] {type(e).__name__}: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
