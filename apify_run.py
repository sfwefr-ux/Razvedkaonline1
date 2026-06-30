"""Обёртка APIFY: запуск актора (парсинг видео/соцсетей).

ВНИМАНИЕ: аккаунт на плане FREE — ограниченные ресурсы.
Тяжёлые запуски делать только по явной команде пользователя.

Использование:
    python apify_run.py <actor-id> --input input.json
    python apify_run.py --whoami            # проверка токена/аккаунта
"""
import argparse
import json
import sys

from env_common import get_key, http_get, http_post, ScoutError


def whoami():
    key = get_key("APIFY_TOKEN")
    status, body = http_get(f"https://api.apify.com/v2/users/me?token={key}")
    d = json.loads(body).get("data", {})
    return {
        "username": d.get("username"),
        "plan": (d.get("plan", {}) or {}).get("id"),
    }


def run_actor(actor_id, payload):
    key = get_key("APIFY_TOKEN")
    url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={key}"
    status, body = http_post(url, payload, {"Content-Type": "application/json"})
    return json.loads(body)


def main():
    p = argparse.ArgumentParser(description="Запуск актора APIFY")
    p.add_argument("actor", nargs="?", help="actor-id, напр. apify~instagram-scraper")
    p.add_argument("--input", help="путь к JSON-файлу входа")
    p.add_argument("--whoami", action="store_true", help="проверить токен")
    args = p.parse_args()
    try:
        if args.whoami or not args.actor:
            info = whoami()
            print(json.dumps(info, ensure_ascii=False))
            if info.get("plan") == "FREE":
                print("[ЛИМИТ] План FREE — тяжёлые акторы беречь.", file=sys.stderr)
            return
        payload = {}
        if args.input:
            with open(args.input, encoding="utf-8") as f:
                payload = json.load(f)
        print("[ЛИМИТ] План FREE — запуск расходует ресурсы.", file=sys.stderr)
        res = run_actor(args.actor, payload)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except ScoutError as e:
        print(f"[ОШИБКА] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
