# -*- coding: utf-8 -*-
"""Ежедневная разведка топ-10 конкурентов: Firecrawl-diff + OSINT + LLM-дайджест.

Используется командой /report в боте.
Результат: daily/competitors_report_YYYY-MM-DD.md + краткий дайджест (возврат).
Срезы страниц хранятся в daily/snapshots/<date>/<slug>.md для сравнения «что нового».

Запуск вручную:  python daily_report.py
"""
import os
import re
import datetime

from env_common import ScoutError
import firecrawl_scrape
import openrouter_agent

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPTS_DIR))
DAILY_DIR = os.path.join(PROJECT_DIR, "daily")
SNAP_DIR = os.path.join(DAILY_DIR, "snapshots")

# Топ-10 публичных конкурентов (из analysis/top10_public_competitors_ranked_2026-06-27)
TARGETS = [
    ("AuroraComp", "https://auroracomp.ru/services/na-2-dveri/"),
    ("КлассТелеком", "https://klasstelecom.ru/montazh-skud/"),
    ("Гарант-СПБ", "https://garant-spb.ru/ustanovka-i-remont-umnyih-elektronnyih-smart-zamkov"),
    ("ЗР / zamkov-remont.ru", "https://zamkov-remont.ru/ceny/ustanovka-jelektronnyh-zamkov/"),
    ("ElectroZamki.ru", "https://electrozamki.ru/servis/spb/ustanovka-elektronnih-zamkov-v-spb"),
    ("БитРейд", "https://bitraid.ru/seti/ustanovka-skud/"),
    ("Master-IT SPB", "https://master-it.spb.ru/videonablyudenie-i-kontrol-dostupa/gotovye-resheniya/videonablyudenie-dlya-pvz/"),
    ("OpenLocks", "https://openlocks.ru/ustanovka-magnitnogo-zamka/"),
    ("НИЦ Застава", "https://xn--80aaahwf8a9aj0b.xn--p1ai/montazh-skud"),
    ("Domofons.info", "https://sankt-peterburg.domofons.info/elektromagnitnyy-zamok-dlya-ulichnoy-kalitki.php"),
]


def slug(name):
    s = re.sub(r"[^0-9a-zA-Zа-яА-Я]+", "_", name).strip("_").lower()
    return s or "x"


def _norm(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def prev_snapshot(sl, today):
    """Последний срез по конкуренту до сегодняшней даты."""
    if not os.path.isdir(SNAP_DIR):
        return None
    dates = sorted(d for d in os.listdir(SNAP_DIR) if d < today)
    for d in reversed(dates):
        p = os.path.join(SNAP_DIR, d, sl + ".md")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                return f.read()
    return None


def save_snapshot(sl, today, text):
    d = os.path.join(SNAP_DIR, today)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sl + ".md"), "w", encoding="utf-8") as f:
        f.write(text or "")


def page_status(prev, cur, err):
    if err:
        return "⚠ страница недоступна"
    if prev is None:
        return "🆕 первый срез"
    if _norm(prev) == _norm(cur):
        return "= без изменений"
    return "🔺 есть изменения"


def generate(progress=None, osint=True):
    today = datetime.date.today().isoformat()
    rows = []
    for name, url in TARGETS:
        sl = slug(name)
        if progress:
            progress(f"🔎 {name}…")
        try:
            content, err = firecrawl_scrape.scrape(url)
        except ScoutError as e:
            content, err = "", str(e)
        status = page_status(prev_snapshot(sl, today), content, err)
        save_snapshot(sl, today, content if not err else f"[ERR] {err}")
        osint_text = ""
        if osint and not err:
            osint_text = openrouter_agent.call_tool(
                "osint_lookup",
                {"target": name, "focus": "услуги, цены, офферы, акции, что нового"},
            )
        rows.append({"name": name, "url": url, "status": status,
                     "osint": osint_text, "err": err})

    digest = _digest(rows, today)
    report_path = _write_report(rows, digest, today)
    return report_path, digest


def _digest(rows, today):
    if progress_changed := [r for r in rows if "изменения" in r["status"]]:
        changed = ", ".join(r["name"] for r in progress_changed)
    else:
        changed = "нет явных изменений на страницах"
    material = "\n\n".join(
        f"### {r['name']} ({r['status']})\nURL: {r['url']}\nOSINT: {r['osint'][:900]}"
        for r in rows
    )
    system = (
        "Ты — ИИ-разведчик проекта «Дверные решения» (Авито, СПб). По данным разведки "
        "конкурентов сделай краткий дайджест на русском: 1) что важного/нового у "
        "конкурентов, 2) 3–5 конкретных рекомендаций, что улучшить в наших объявлениях "
        "(СКУД и электронные замки). Кратко, по пунктам, без воды."
    )
    prompt = f"Дата: {today}. Страницы с изменениями: {changed}.\n\nДанные:\n{material}"
    return openrouter_agent.complete(prompt, system=system)


def _write_report(rows, digest, today):
    os.makedirs(DAILY_DIR, exist_ok=True)
    path = os.path.join(DAILY_DIR, f"competitors_report_{today}.md")
    lines = [f"# Ежедневная разведка конкурентов — {today}", "",
             "## Дайджест (что нового и что улучшить)", "", digest, "",
             "## По конкурентам", ""]
    for i, r in enumerate(rows, 1):
        lines.append(f"### {i}. {r['name']} — {r['status']}")
        lines.append(f"URL: {r['url']}")
        if r["err"]:
            lines.append(f"Ошибка: {r['err']}")
        if r["osint"]:
            lines.append("")
            lines.append("OSINT:")
            lines.append(r["osint"])
        lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


if __name__ == "__main__":
    p, d = generate(progress=lambda m: print(m))
    print("\n=== ОТЧЁТ:", p, "===\n")
    print(d)
