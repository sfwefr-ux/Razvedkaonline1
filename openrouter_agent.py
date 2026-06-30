"""FC-агент разведчика на OpenRouter: LLM сам выбирает и вызывает инструменты.

Режим Function Calling: модель видит описания инструментов и сама решает,
какие вызвать (или ответить напрямую). Без жёсткого if/else-роутинга.

Инструменты:
    perplexity_search(query) — факты/ниша/регламенты Авито (веб-поиск)
    firecrawl_scrape(url)    — снять публичную страницу конкурента
    apify_run(actor, input)  — парсинг видео/соцсетей (план FREE — дорого)

Зависимостей нет.
"""
import os
import json

from env_common import get_key, http_post, ScoutError
import perplexity_ask
import firecrawl_scrape
import apify_run

MODEL = os.environ.get("OPENROUTER_MODEL", "openai/gpt-4o-mini")

SYSTEM = (
    "Ты — ИИ-разведчик проекта «Дверные решения» (Авито, СПб и ЛО): установка "
    "электронных и умных замков, СКУД, домофонов, электромагнитных/электромеханических "
    "замков, замков на калитки и для ПВЗ. Твоя задача — помогать делать топовые "
    "объявления, анализировать конкурентов, подбирать ключевые слова, следить за "
    "регламентами Авито. У тебя есть инструменты — вызывай их сам, когда нужны свежие "
    "факты (perplexity_search), страница конкурента (firecrawl_scrape), парсинг "
    "видео/соцсетей (apify_run) или открытая разведка по конкретной компании "
    "(osint_lookup). Если можешь ответить без инструментов — отвечай сразу. Пиши "
    "по-русски, кратко, структурно, по делу. Только публичные данные, без персональных "
    "данных частных лиц, без обхода капч/авторизации/антибота."
)

TOOLS = [
    {"type": "function", "function": {
        "name": "perplexity_search",
        "description": "Поиск фактов, исследование ниши, регламенты Авито, цены, тренды — через Perplexity с веб-поиском. Используй, когда нужны актуальные внешние данные.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Поисковый запрос на русском"}
        }, "required": ["query"]},
    }},
    {"type": "function", "function": {
        "name": "firecrawl_scrape",
        "description": "Снять публичную веб-страницу (сайт или объявление конкурента) в markdown. Используй для разбора конкретной страницы по URL.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "Публичный URL"}
        }, "required": ["url"]},
    }},
    {"type": "function", "function": {
        "name": "apify_run",
        "description": "Запустить актор APIFY для парсинга видео/соцсетей. Дорого (план FREE) — вызывай только если пользователь явно просит видео/соцсети.",
        "parameters": {"type": "object", "properties": {
            "actor": {"type": "string", "description": "id актора, напр. apify~instagram-scraper"},
            "input": {"type": "object", "description": "входные параметры актора"}
        }, "required": ["actor"]},
    }},
    {"type": "function", "function": {
        "name": "osint_lookup",
        "description": "OSINT — открытая разведка по публичным источникам о компании/конкуренте/бренде: профиль, услуги, цены/офферы, регионы, сайт и соцсети, репутация/отзывы. Только публичные бизнес-данные, без персональных данных частных лиц.",
        "parameters": {"type": "object", "properties": {
            "target": {"type": "string", "description": "Название компании/конкурента/бренда"},
            "focus": {"type": "string", "description": "На чём сфокусироваться (услуги, цены, отзывы, соцсети) — опционально"}
        }, "required": ["target"]},
    }},
]


def call_tool(name, args):
    try:
        if name == "perplexity_search":
            ans, cites = perplexity_ask.ask(args.get("query", ""))
            if cites:
                ans += "\n\nИсточники:\n" + "\n".join(
                    str(c if isinstance(c, str) else c.get("url", c)) for c in cites[:5]
                )
            return ans
        if name == "firecrawl_scrape":
            content, err = firecrawl_scrape.scrape(args.get("url", ""))
            return f"[НЕДОСТУПНО] {err}" if err else content[:6000]
        if name == "apify_run":
            res = apify_run.run_actor(args.get("actor", ""), args.get("input", {}) or {})
            return json.dumps(res, ensure_ascii=False)[:4000]
        if name == "osint_lookup":
            target = args.get("target", "")
            focus = args.get("focus", "")
            q = (f"Проведи OSINT по открытым публичным источникам о: {target}. "
                 f"{('Фокус: ' + focus + '. ') if focus else ''}"
                 "Дай только публичную бизнес-информацию: профиль компании, услуги, "
                 "цены/офферы, регионы работы, сайт и соцсети, репутация и отзывы, "
                 "сильные и слабые стороны. НЕ приводи персональные данные частных лиц "
                 "(телефоны, ФИО физлиц, переписки). Ответ структурно, по-русски.")
            ans, cites = perplexity_ask.ask(q)
            if cites:
                ans += "\n\nИсточники:\n" + "\n".join(
                    str(c if isinstance(c, str) else c.get("url", c)) for c in cites[:6]
                )
            return ans
    except ScoutError as e:
        return f"[ОШИБКА инструмента {name}] {e}"
    return f"Неизвестный инструмент: {name}"


def _chat(messages):
    key = get_key("OPENROUTER_API_KEY")
    status, body = http_post(
        "https://openrouter.ai/api/v1/chat/completions",
        {"model": MODEL, "messages": messages, "tools": TOOLS},
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    return json.loads(body)


def complete(prompt, system=None):
    """Прямой ответ LLM без инструментов — для синтеза/сводок."""
    key = get_key("OPENROUTER_API_KEY")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    status, body = http_post(
        "https://openrouter.ai/api/v1/chat/completions",
        {"model": MODEL, "messages": messages},
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    resp = json.loads(body)
    if "choices" not in resp:
        return f"[ОШИБКА OpenRouter] {json.dumps(resp, ensure_ascii=False)[:300]}"
    return resp["choices"][0]["message"].get("content") or ""


def run(user_message, max_steps=5, progress=None):
    """Прогон с tool-calling. progress(text) — колбэк промежуточных шагов."""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": user_message},
    ]
    for _ in range(max_steps):
        resp = _chat(messages)
        if "choices" not in resp:
            return f"[ОШИБКА OpenRouter] {json.dumps(resp, ensure_ascii=False)[:400]}"
        msg = resp["choices"][0]["message"]
        messages.append(msg)
        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            return msg.get("content") or "(пустой ответ модели)"
        for tc in tool_calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except ValueError:
                args = {}
            if progress:
                shown = ", ".join(f"{k}={v}" for k, v in args.items())[:90]
                progress(f"🔧 вызываю {name}({shown})")
            result = call_tool(name, args)
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": result,
            })
    return "(не уложился в лимит шагов — уточни запрос)"


if __name__ == "__main__":
    import sys
    q = sys.argv[1] if len(sys.argv) > 1 else "Привет, что ты умеешь?"
    print(run(q, progress=lambda m: print("[шаг]", m)))
