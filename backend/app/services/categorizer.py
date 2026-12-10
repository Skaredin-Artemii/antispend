import re
from typing import Iterable

# slug категории → список ключевых слов (в нижнем регистре)
# Порядок важен: первое совпадение выигрывает
RULES: list[tuple[str, list[str]]] = [
    (
        "groceries",
        [
            "продукт", "магнит", "пятёроч", "пятероч", "перекрёст", "перекрест",
            "лента", "ашан", "дикси", "вкусвилл", "самокат", "fix price", "фикс прайс",
            "supermarket", "grocery", "auchan", "metro cash",
        ],
    ),
    (
        "food",
        [
            "кафе", "кофе", "ресторан", "столов", "макдак", "mcdonald", "kfc",
            "burger", "пицц", "pizza", "суши", "шаурм", "блин", "вкусно и точк",
            "dodo", "додо", "coffee", "cafe", "restaurant", "bar", "бар ",
            "паб", "pub",
        ],
    ),
    (
        "transport",
        [
            "такси", "taxi", "яндекс.такси", "яндекс такси", "uber", "ситимобил",
            "метро", "автобус", "троллейбус", "трамвай", "электричк", "ржд",
            "аэроэкспресс", "бензин", "азс", "лукойл", "газпромнефть",
            "роснефт", "тнк", "заправк", "каршер", "каршеринг", "делимобил",
            "самокат аренда", "whoosh", "юринт",
        ],
    ),
    (
        "health",
        [
            "аптек", "аптеч", "здоров", "клиник", "медиц", "больниц", "поликлин",
            "стоматолог", "анализ", "мрт", "кт ", "узи", "pharmacy", "health",
        ],
    ),
    (
        "study",
        [
            "книг", "учебн", "курс", "обучен", "образова", "школ", "универ",
            "институт", "coursera", "udemy", "skillbox", "skillfactory",
            "яндекс.практикум", "нетология", "book", "course",
        ],
    ),
    (
        "subscriptions",
        [
            "подписк", "netflix", "spotify", "apple music", "apple one",
            "яндекс.плюс", "яндекс плюс", "youtube premium", "vk музыка",
            "vk music", "иви", "ivi", "кинопоиск", "okko", "premiere",
            "amazon prime", "telegram premium", "patreon", "subscription",
        ],
    ),
    (
        "entertainment",
        [
            "кино", "театр", "concert", "концерт", "развлеч", "игр", "steam",
            "playstation", "xbox", "nintendo", "боулинг", "квест", "музей",
            "зоопарк", "аквапарк", "аттракцион", "cinema", "theatre",
        ],
    ),
]


def _normalize(s: str) -> str:
    return (s or "").strip().lower()


def detect_category_slug(merchant: str | None, note: str | None = None) -> str | None:
    """Возвращает slug категории по ключевым словам в мерчанте или заметке."""
    haystack = _normalize(merchant) + " " + _normalize(note)
    if not haystack.strip():
        return None

    for slug, keywords in RULES:
        for kw in keywords:
            if kw in haystack:
                return slug
    return None


def detect_categories_bulk(rows: Iterable[str | None]) -> list[str | None]:
    return [detect_category_slug(m) for m in rows]