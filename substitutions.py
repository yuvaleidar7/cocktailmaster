# substitutions.py
"""החלפות מרכיבים: מילון קבוע של תחליפים נפוצים וכללי אצבע לפי סוג המשקה. בלי AI ובלי עלות."""
import json
import re
from pathlib import Path

_DATA = json.loads((Path(__file__).parent / "substitutions.json").read_text(encoding="utf-8"))
TIPS = _DATA["tips"]
SWAPS = {name: {"role": entry["role"], "swaps": entry["swaps"]} for name, entry in _DATA["swaps"].items()}

# ערך עם "of" מדויק יותר מהמצרך הכללי, לפי השם (match), הכמות הכתובה (measure) או הנפח (from_ml):
# בננה בתוך Fresh Fruit, פלח לימון לקישוט בתוך Lemon Juice
_SPECIFIC = [(name, entry) for name, entry in _DATA["swaps"].items() if "of" in entry]

_CREAMY = {"Cream", "Milk", "Cream Liqueur", "Ice Cream", "Coconut Cream", "Yoghurt"}
_FIZZY = {"Soda Water", "Tonic Water", "Cola", "Ginger Ale / Ginger Beer", "Lemon-Lime Soda", "Sparkling Wine", "Beer"}
_CITRUS = {"Lemon Juice", "Lime Juice"}
_SOUR_FROM = 3    # מתחת לזה הלימון רק מרענן
_STRONG_FROM = 20  # אחוז אלכוהול בכוס


def _is_specific(entry, name, ingredient, measure, ml):
    parents = entry["of"]
    if isinstance(parents, str):
        parents = [parents]
    return (ingredient.key in parents
            and re.search(entry.get("match", ""), name, re.I) is not None
            and re.search(entry.get("measure", ""), measure, re.I) is not None
            and ml >= entry.get("from_ml", 0))


def swap_name(name, ingredient, measure="", ml=0):
    """שם הערך במילון עבור מצרך במתכון, או None כשאין לו ערך"""
    for specific, entry in _SPECIFIC:
        if _is_specific(entry, name, ingredient, measure, ml):
            return specific
    if ingredient.key in SWAPS:
        return ingredient.key
    return None


def swaps_for(item, alcohol_free):
    """התחליפים של מצרך במתכון. למשקה בלי אלכוהול לא מציעים תחליף עם אלכוהול"""
    return [(name, how) for name, how, *alcohol in SWAPS[item["swap"]]["swaps"] if not (alcohol and alcohol_free)]


def drink_family(needed, profile, abv):
    """סוג המשקה, שקובע איזה כלל אצבע מתאים: "creamy", "sour", "long", "strong", "other" או None"""
    keys = set(needed)
    if "Tomato Juice" in keys:
        return None  # משקה מלוח: הכללים על סוכר ולימון לא מתאימים לו
    if keys & _CREAMY:
        return "creamy"
    if keys & _CITRUS and profile["sour"] >= _SOUR_FROM:
        return "sour"
    if keys & _FIZZY:
        return "long"
    if abv >= _STRONG_FROM:
        return "strong"
    return "other"
