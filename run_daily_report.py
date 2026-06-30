# -*- coding: utf-8 -*-
"""Автоматический запуск ежедневной разведки: отчёт -> дайджест в Telegram -> запись трат.

Ключи и chat_id берутся из переменных окружения (никаких секретов в коде).
"""
import os
import datetime
import traceback

import daily_report
from env_common import get_key, http_post, ScoutError

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(SCRIPTS_DIR, "daily_report.log")


def log(msg):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} | {msg}"
    print(line)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def send(text):
    token = get_key("TELEGRAM_BOT_TOKEN")
    chat = get_key("ALLOWED_CHAT_ID")
    try:
        http_post(f"https://api.telegram.org/bot{token}/sendMessage",
                  {"chat_id": chat, "text": text[:4000]},
                  {"Content-Type": "application/json"})
    except ScoutError as e:
        log(f"telegram send error: {e}")


def main():
    log("=== старт авто-отчёта ===")
    send("🌅 Доброе утро! Запускаю ежедневную разведку топ-10 конкурентов…")
    try:
        path, digest = daily_report.generate(progress=lambda m: log(m))
    except Exception as e:
        log("ОШИБКА: " + repr(e) + "\n" + traceback.format_exc())
        send(f"⚠ Авто-отчёт упал: {e}")
        return
    send("📋 ДАЙДЖЕСТ УТРЕННЕЙ РАЗВЕДКИ:\n\n" + (digest or "(пусто)")[:3500])
    send(f"Полный отчёт: {os.path.basename(path)}")
    log(f"=== готово: {path} ===")


if __name__ == "__main__":
    main()
