#!/usr/bin/env python3
"""Refresh member counts from public t.me pages and rebuild README.md. Usage: update.py [--check]"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
HEAD = """# Русскоязычные Telegram-чаты про Claude Code, Codex, вайбкодинг и ИИ-агентов

{total} живых чатов на русском, где можно задать вопрос и получить ответ от людей. Здесь только чаты, каналов нет.

Число участников обновлено {updated}. Активность проверена {activity}: в каждом чате за последнюю неделю писали люди.
"""
TAIL = """
## Как я отбирал

- Чат публичный, говорят в основном по-русски.
- Тема: Claude Code, Codex, вайбкодинг, ИИ-агенты или LLM в разработке.
- За неделю перед проверкой в чате общались. Чаты, где почти одна реклама, не беру.

«Сообщений в день» — грубая оценка по последним сообщениям на дату проверки. «По заявке» значит, что вступление одобряют админы.

## Как добавить чат

Открой [issue](https://github.com/ohld/ru-ai-chats/issues/new) или пришли PR в `chats.json`: ссылка, тема, одно предложение о чате. README собирает `python3 update.py`.

Список ведёт Дэн Охлопков: канал [@danokhlopkov](https://t.me/danokhlopkov), чат [@ohld_chat](https://t.me/ohld_chat), сайт [okhlopkov.com](https://okhlopkov.com/ru/chat/). Мой чат стоит в списке первым.
"""


def parse_members(html):
    found = re.search(r'tgme_page_extra">\s*([\d\s\u00a0]+) members?', html)
    return int(re.sub(r"\D", "", found[1])) if found else None


def fetch_members(username):
    request = urllib.request.Request(f"https://t.me/{username}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return parse_members(response.read().decode())


def ru_date(iso):
    return ".".join(reversed(iso.split("-")))


def render(data, stats):
    chats = [c for s in data["sections"] for c in s["chats"]]
    out = [HEAD.format(total=len(chats), updated=ru_date(stats["updated"]), activity=ru_date(data["activity_checked"]))]
    for section in data["sections"]:
        out.append(f"\n## {section['title']}\n\n| Чат | О чём | Участники | Сообщений в день | Вход |\n|---|---|---:|---|---|")
        for c in section["chats"]:
            members = f"{stats['members'][c['u']]:,}".replace(",", " ")
            entry = "по заявке" if c.get("request") else "свободный"
            out.append(f"| [{c['name']}](https://t.me/{c['u']}) | {c['about']} | {members} | {c['activity']} | {entry} |")
    return "\n".join(out) + "\n" + TAIL


def main():
    data = json.loads((ROOT / "chats.json").read_text())
    stats_file = ROOT / "stats.json"
    stats = json.loads(stats_file.read_text()) if stats_file.exists() else {"members": {}}
    if "--check" in sys.argv:
        assert parse_members('<div class="tgme_page_extra">1 576 members, 291 online</div>') == 1576
        assert parse_members('<div class="tgme_page_extra">14 100 subscribers</div>') is None
        assert (ROOT / "README.md").read_text() == render(data, stats), "README is stale, run update.py"
        return
    failed = []
    for chat in (c for s in data["sections"] for c in s["chats"]):
        members = fetch_members(chat["u"])
        if members is None:
            failed.append(chat["u"])
        else:
            stats["members"][chat["u"]] = members
        time.sleep(1)
    if failed:  # nothing is written, so the visible date never covers a chat that was not read
        sys.exit("t.me shows no member count, fix or remove: " + ", ".join(failed))
    stats["updated"] = datetime.now(timezone.utc).date().isoformat()
    stats_file.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "README.md").write_text(render(data, stats))


if __name__ == "__main__":
    main()
