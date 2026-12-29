import json
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser

BRANDS = {
    "Catrice": ('"Catrice"', ["catrice"]),
    "Deliplus": ('"Deliplus" maquillaje', ["deliplus"]),
    "Rimmel London": ('"Rimmel London" OR "Rimmel"', ["rimmel"]),
    "Rhode": ('"Rhode" "Hailey Bieber"', ["rhode"]),
    "L'Oréal Paris": ('"L\'Oréal Paris" maquillaje', ["l'oréal paris", "l’oréal paris", "loreal paris"]),
    "e.l.f. Cosmetics": ('"e.l.f. Cosmetics" OR "elf Cosmetics"', ["e.l.f", "elf cosmetics"]),
    "Fenty Beauty": ('"Fenty Beauty"', ["fenty"]),
    "Rare Beauty": ('"Rare Beauty"', ["rare beauty"]),
    "Charlotte Tilbury": ('"Charlotte Tilbury"', ["charlotte tilbury"]),
    "MAC Cosmetics": ('"MAC Cosmetics"', ["mac cosmetics", "m·a·c", "mac "]),
    "Essence": ('"Essence Cosmetics" OR "essence maquillaje"', ["essence"]),
    "SHEGLAM": ('"SHEGLAM"', ["sheglam"]),
}

CATEGORIES = {
    "Colaboración": ["colaboración", "colabora", "colab", "junto a", "x ", "alianza", "collab"],
    "Evento": ["evento", "pop-up", "popup", "desfile", "festival", "inauguración",
               "tienda", "abre", "campaña", "embajadora", "pop up"],
    "Lanzamiento": ["lanza", "lanzamiento", "nuevo", "nueva", "novedad", "colección",
                    "llega", "presenta", "estrena", "edición limitada", "launch"],
}

START = datetime(2026, 1, 1, tzinfo=timezone.utc)   # el histórico empieza aquí
DAILY_WINDOW = "7d"                                   # búsqueda diaria normal
OUTPUT = Path("news.json")

def classify(title):
    t = title.lower()
    for category, words in CATEGORIES.items():
        if any(w in t for w in words):
            return category
    return None

def fetch_brand(brand, query, aliases, extra):
    q = urllib.parse.quote(f"{query} {extra}")
    url = f"https://news.google.com/rss/search?q={q}&hl=es&gl=ES&ceid=ES:es"
    feed = feedparser.parse(url)
    items = []
    for e in feed.entries:
        title = e.get("title", "")
        if not any(a in title.lower() for a in aliases):
            continue
        category = classify(title)
        published = e.get("published_parsed")
        if category is None or not published:
            continue
        items.append({
            "brand": brand,
            "title": title,
            "link": e.get("link", ""),
            "source": (e.get("source") or {}).get("title", ""),
            "date": datetime(*published[:6], tzinfo=timezone.utc).isoformat(),
            "category": category,
        })
    return items

def month_windows():
    """Lista de (inicio, fin) por meses desde START hasta hoy."""
    now = datetime.now(timezone.utc)
    windows, cur = [], START
    while cur <= now:
        nxt = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1, tzinfo=timezone.utc)
        windows.append((cur, nxt))
        cur = nxt
    return windows

def main():
    data = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    by_link = {i["link"]: i for i in data.get("items", [])}
    backfilled = data.get("backfilled", False)

    if backfilled:
        searches = [f"when:{DAILY_WINDOW}"]
    else:
        searches = [f"after:{a:%Y-%m-%d} before:{b:%Y-%m-%d}" for a, b in month_windows()]
        print(f"Primera ejecución: rellenando histórico ({len(searches)} meses)")

    for brand, (query, aliases) in BRANDS.items():
        for extra in searches:
            try:
                for item in fetch_brand(brand, query, aliases, extra):
                    by_link[item["link"]] = item
            except Exception as exc:  # una búsqueda que falla no rompe el resto
                print(f"[aviso] {brand} {extra}: {exc}")
            time.sleep(0.5)  # pausa para no saturar a Google

    items = [i for i in by_link.values() if datetime.fromisoformat(i["date"]) >= START]
    items.sort(key=lambda i: i["date"], reverse=True)

    OUTPUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(),
        "backfilled": True,
        "items": items,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(items)} noticias guardadas")

if __name__ == "__main__":
    main()
