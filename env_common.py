"""Общие хелперы для скриптов разведчика: ключи из env, HTTP, ошибки.

Зависимостей нет — только стандартная библиотека.
Ключи берутся из переменных окружения, в код/логи не попадают.
"""
import json
import os
import urllib.request
import urllib.error


class ScoutError(Exception):
    """Понятная ошибка инструмента разведчика."""


def get_key(name):
    val = os.environ.get(name)
    if not val:
        raise ScoutError(
            f"Нет ключа {name} в переменных окружения. "
            f"Задай его перед запуском (этот инструмент без него не работает)."
        )
    return val


def http_post(url, payload, headers, timeout=90):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise ScoutError(f"HTTP {e.code} от {url}: {body}")
    except urllib.error.URLError as e:
        raise ScoutError(f"Сеть недоступна для {url}: {e.reason}")


def http_get(url, headers=None, timeout=90):
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise ScoutError(f"HTTP {e.code} от {url}: {body}")
    except urllib.error.URLError as e:
        raise ScoutError(f"Сеть недоступна для {url}: {e.reason}")
