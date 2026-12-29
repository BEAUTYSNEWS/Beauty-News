import json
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

KEEP_DAYS = 30
SEARCH_WINDOW = "7d"
OUTPUT = Path("news.json")

def classify(title: str):
    t = title.lower()
    for category, words in CATEGORIES.items():
        if any(w in t for w in words):
            return category
    return None

def fetch_brand(brand, query, aliases):
    q = urllib.parse.quote(f"{query} when:{SEARCH_WINDOW}")
    url = f"https://news.google.com/rss/search?q={q}&hl=es&gl=ES&ceid=ES:es"
    feed = feedparser.parse(url)
    items = []
    for e in feed.entries:
        title = e.get("title", "")
        if not any(a in title.lower() for a in aliases):
            continue
        category = classify(title)
        if category is None:
            continue
        published = e.get("published_parsed")
        if not published:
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

def main():
    old = json.loads(OUTPUT.read_text(encoding="utf-8"))["items"] if OUTPUT.exists() else []
    by_link = {i["link"]: i for i in old}

    for brand, (query, aliases) in BRANDS.items():
        try:
            for item in fetch_brand(brand, query, aliases):
                by_link[item["link"]] = item
        except Exception as exc:
            print(f"[aviso] {brand}: {exc}")

    limit = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    items = [i for i in by_link.values() if datetime.fromisoformat(i["date"]) >= limit]
    items.sort(key=lambda i: i["date"], reverse=True)

    OUTPUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(),
        "items": items,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(items)} noticias guardadas")

if __name__ == "__main__":
    main()
