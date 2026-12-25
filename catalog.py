# catalog.py
"""טוען את הקטלוג הממוזג (IBA + Kaggle) ומדרג קוקטיילים לפי מה שיש בבר ולפי הטעם הרצוי."""
import json
from collections import Counter
from pathlib import Path

import flavor_engine as fe
import popularity
import shopping

ROOT = Path(__file__).parent


# נמעכים לתוך המשקה גם כשהם רשומים כפרוסות או עלים, ולכן הם לא קישוט
_MUDDLED = {"Mint", "Fresh Herbs", "Fresh Ginger", "Hot Sauce / Chili", "Fresh Fruit", "Cucumber"}


def _is_decoration(measure, ingredient, ml):
    """פרוסת לימון על שפת הכוס: אפשר להכין את המשקה גם בלעדיה, אז היא לא נחשבת חסרה"""
    measure = measure.lower()
    return not ml and ("garnish" in measure
                       or "slice" in measure and ingredient.key not in _MUDDLED)


def _prepare(drink):
    """מחשב פעם אחת לכל מתכון את פרופיל הטעם ואת רשימת המרכיבים הדרושים"""
    parts, needed, items = [], {}, []
    for item in drink["ingredients"]:
        ingredient, key = fe.identify(item["name"]), None
        optional = "optional" in f"{item['name']} {item['measure']}".lower()
        name = fe.display_name(item["name"], ingredient)
        if ingredient:
            ml = fe.measure_to_ml(item["measure"], ingredient, item["name"])
            parts.append((ingredient, ml))
            if not (ingredient.staple or optional or _is_decoration(item["measure"], ingredient, ml)):
                needed[ingredient.key] = ingredient
                key = ingredient.key
        if optional and "optional" not in name.lower():
            name += " (optional)"
        items.append({"measure": fe.recipe_amount(item["measure"], ingredient, item["name"]), "name": name, "key": key})
    plan = shopping.plan_data(drink)
    for item, line in zip(items, plan["items"], strict=True):
        item["shop"] = line  # הכמות לרשימת הקניות ולחישוב לפי מספר מנות
    profile, abv = fe.flavor_profile(parts)
    steps, notes = fe.split_notes(fe.preparation_steps(fe.text_to_ml(fe.plain_text(drink["preparation"]))))
    return {
        **drink, "ingredients": items, "preparation": steps, "notes": notes,
        "rare": sorted(needed.keys() & fe.SPECIAL),
        "yield": plan["yield"], "yield_unit": plan["yield_unit"],
        "flavor": {axis: fe.rating(value) for axis, value in profile.items()}, "_taste": profile,
        # לפי המצרכים ולא לפי האחוז: גם כפית רום במשקה גדול היא אלכוהול
        "abv": abv, "alcohol_free": not any(ingredient.abv for ingredient, _ in parts),
        "tags": fe.flavor_tags(profile), "_needed": needed,
        "_spirits": {key for key, ing in needed.items() if ing.category == fe.SPIRIT},
    }


def _with_versions(drink):
    """מתכון עם מצרך נדיר מקבל גם גרסה יומיומית, עם טעם שמחושב מחדש"""
    prepared = _prepare(drink)
    everyday = fe.everyday_version(drink["ingredients"], drink["preparation"])
    if everyday:
        prepared["_everyday"] = _prepare({**drink, "ingredients": everyday[0], "preparation": everyday[1]})
    return prepared


COCKTAILS = [_with_versions(d) for d in json.loads((ROOT / "cocktails.json").read_text(encoding="utf-8"))]


def _add_popularity(drinks):
    """הדירוג תלוי בשכיחות המצרכים בכל הקטלוג, ולכן הוא מחושב אחרי שכל המשקאות נטענו"""
    counts = Counter(key for drink in drinks for key in drink["_needed"])
    for drink in drinks:
        drink["popularity"] = popularity.tier(drink["name"], drink["_needed"], counts, len(drinks), fe.SPECIAL)
        if "_everyday" in drink:
            drink["_everyday"]["popularity"] = drink["popularity"]


_add_popularity(COCKTAILS)

# הערך הגבוה ביותר שקיים בכל ציר: אין טעם "להעניש" על משקה חמוץ ממה שיש בקטלוג
_MAX = {axis: max(d["_taste"][axis] for d in COCKTAILS) for axis in fe.AXES}


def ingredient_menu():
    """
    המרכיבים לבחירה, לפי קבוצה, מהנפוץ לנדיר, בלי מה שאין לרוב האנשים בבית.
    aliases: שמות מותגים, כדי שחיפוש "cointreau" ימצא את "Orange Liqueur".
    """
    counts, categories, aliases = Counter(), {}, {"Cola": {"coke"}}
    for drink in json.loads((ROOT / "cocktails.json").read_text(encoding="utf-8")):
        for item in drink["ingredients"]:
            aliases.setdefault(fe.identify(item["name"]).key, set()).add(item["name"].lower())
    categories.update({ingredient.key: ingredient.category for _, ingredient in fe._COMPILED})
    for drink in COCKTAILS:
        needed = drink["_needed"].keys() | drink.get("_everyday", {"_needed": {}})["_needed"].keys()
        for generic, kinds in fe._ACCEPTS.items():  # "Rum" סתם נספר לרום לבן וגם לכהה
            if generic in needed:
                needed |= kinds
        counts.update(needed - fe.SPECIAL - fe._ACCEPTS.keys())
    return [
        {"category": category,
         "items": [{"name": k, "count": n, "aliases": sorted(aliases.get(k, ()))} for k, n in counts.most_common() if categories[k] == category]}
        for category in fe.CATEGORY_WEIGHT
    ]


def _match(drink, owned):
    """אחוז ההתאמה: משקל המרכיבים שיש למשתמש מתוך משקל כל מה שהמתכון דורש"""
    have = total = 0
    missing = []
    for key, ingredient in drink["_needed"].items():
        weight = fe.CATEGORY_WEIGHT[ingredient.category]
        total += weight
        if fe.has_ingredient(key, owned):
            have += weight
        else:
            missing.append(key)
    return round(100 * have / total) if total else 0, missing


# כמה שוקלים המצרכים בציון הסופי, לפי הדגש שהמשתמש בחר (השאר הוא הטעם)
FOCUS = {"balanced": 0.5, "ingredients": 0.8, "taste": 0.2}
MAX_TO_ADD = 3  # לא מציעים משקה שדורש להוסיף יותר מזה, אלא אם אין מספיק אחרים
PAGE = 5
RARE_PENALTY = 12  # נקודות שיורדות על כל מצרך שאין לרוב האנשים בבית


def _ease(match, missing):
    """0-100: כמה קל להכין עם מה שיש. כל מרכיב שצריך להוסיף מוריד הרבה."""
    return 0.8 * max(0, 100 - 22 * len(missing)) + 0.2 * match


def _limit_additions(found):
    """מסנן משקאות שדורשים הרבה תוספות, ומרחיב את הגבול רק כשיש פחות מחמישה"""
    for limit in range(MAX_TO_ADD, 20):
        kept = [d for d in found if len(d["missing"]) <= limit]
        if len(kept) >= min(PAGE, len(found)):
            return kept
    return found


# מצרכים שיש בהם אלכוהול. לא שימושיים למי שביקש משקה בלי אלכוהול
_ALCOHOLIC = {ingredient.key for _, ingredient in fe._COMPILED if ingredient.abv}
_KNOWN = {ingredient.key for _, ingredient in fe._COMPILED}


def known_ingredients(names):
    """רק השמות שקיימים בתפריט, בלי כל טקסט אחר שנשלח לשרת"""
    return sorted(set(names) & _KNOWN)


def _names(keys):
    keys = sorted(keys)
    return keys[0] if len(keys) == 1 else f"{', '.join(keys[:-1])} and {keys[-1]}"


def _notice(ignored, owned, using, filled):
    """משפט אחד או שניים שמסבירים למשתמש למה מופיעים משקאות שלא לפי כל מה שסימן"""
    parts = []
    if ignored:
        parts.append(f"Alcohol-free drinks can't include {_names(ignored)}, so we left that out.")
    if filled:
        who = _names(owned) if len(owned) == 1 else "your ingredients"
        parts.append(f"No cocktail here fits {who}, so these are the closest ideas." if not using else
                     f"Only {using} here {'uses' if using == 1 else 'use'} {who}. After that come the closest ideas.")
    return " ".join(parts)


FAMILIARITY = {
    "any": {popularity.CLASSIC, popularity.POPULAR, popularity.UNCOMMON, popularity.RARE_GEM},
    "known": {popularity.CLASSIC, popularity.POPULAR},
    "rare": {popularity.UNCOMMON, popularity.RARE_GEM},
}


def _own_notice(owned, total):
    """במצב "מה שיש לי" לא משלימים לחמישה, אז מסבירים למה יש מעט"""
    if not owned:
        return "Tick what you have at home to see what you can make."
    if not total:
        return "Nothing here can be made with only what you ticked. Tick more, or switch to “All that fit”."
    return ""


def search(ingredients=(), flavors=None, offset=0, limit=PAGE, focus="balanced", mode="plan", familiarity="any"):
    """
    ingredients: שמות מרכיבים מהתפריט. flavors: {ציר: 1-10}, רק הטעמים שהמשתמש קבע (strong: 0 = בלי אלכוהול).
    focus: "balanced" (חצי-חצי), "ingredients" או "taste". משפיע רק כשנבחרו גם מצרכים וגם טעמים.
    mode: "plan" מציע גם משקאות שחסר להם משהו. "own" מחזיר רק מה שאפשר להכין עכשיו, גם אם זה פחות מחמישה.
    familiarity: "any", "known" (מוכרים) או "rare" (פחות מוכרים), לפי popularity.py.
    מצרך נדיר לא פוסל משקה אלא מוריד לו ציון, ולמשקה כזה יש גם גרסה יומיומית ב-"versions".
    מחזיר {"total", "ready", "notice", "spirits", "results"}, מהמתאים ביותר ומטה.
    כל בחירה מחזירה לפחות חמישה משקאות: כשאין מספיק, מוסיפים בסוף את הקרובים ביותר ("extra").
    """
    targets = flavors or {}
    dry = targets.get("strong") == 0
    known = set(ingredients) & _KNOWN
    if ingredients and not known:
        return {"total": 0, "ready": 0, "spirits": [], "notice": "", "results": []}
    ignored = known & _ALCOHOLIC if dry else set()
    owned = known - ignored
    spirits = {i.key for _, i in fe._COMPILED if i.category == fe.SPIRIT} & owned
    reachable = {axis: min(value, _MAX[axis]) for axis, value in targets.items()}

    def fits(drink):
        """סינון קשיח: משקה הבסיס שנבחר, ובקשה מפורשת למשקה בלי אלכוהול"""
        if dry and not drink["alcohol_free"]:
            return False
        return not spirits or any(fe.has_ingredient(s, spirits) for s in drink["_spirits"])

    def rate(drink):
        """מדרג גרסה אחת של משקה"""
        match, missing = _match(drink, owned)
        fit = fe.flavor_fit(drink["_taste"], reachable)
        if owned and targets:
            score = FOCUS[focus] * _ease(match, missing) + (1 - FOCUS[focus]) * fit
        else:
            score = _ease(match, missing) if owned else (fit or 0)
        score = max(0, score - RARE_PENALTY * len(drink["rare"]))
        return {
            **{k: v for k, v in drink.items() if not k.startswith("_")},
            "match": match if owned else None, "fit": fit,
            "missing": missing if owned else [], "needed_count": len(drink["_needed"]),
            "ready": bool(owned) and not missing, "extra": bool(owned) and match == 0,
            "score": round(score), "_exact": score,
        }

    found = []
    for drink in COCKTAILS:
        if drink["popularity"] not in FAMILIARITY[familiarity]:
            continue
        recipes = {"original": drink}
        if "_everyday" in drink:
            recipes["everyday"] = drink["_everyday"]
        versions = {name: rate(recipe) for name, recipe in recipes.items() if fits(recipe)}
        if mode == "own":
            versions = {name: version for name, version in versions.items() if version["ready"]}
        if not versions:
            continue
        # הגרסה שמתאימה יותר קובעת את הדירוג ומוצגת ראשונה, והשנייה זמינה בלחיצה
        shown = max(versions, key=lambda name: (not versions[name]["extra"], versions[name]["_exact"]))
        found.append({**versions[shown], "version": shown, "versions": versions if "_everyday" in drink else {},
                      "original_rare": drink["rare"]})

    # בשוויון: טעם קרוב יותר, פחות תוספות, ואז מתכון פשוט יותר
    found.sort(key=lambda d: (-d["_exact"], -(d["fit"] or 0), len(d["missing"]), d["needed_count"], d["source"] != "IBA", d["name"]))
    using, extra = [d for d in found if not d["extra"]], [d for d in found if d["extra"]]
    if owned:
        using = _limit_additions(using)
    if not dry:  # משקאות בלי אלכוהול יש מעט, אז שם מציעים את כולם
        extra = extra[:max(0, PAGE - len(using))]
    found = using + extra
    for drink in found:
        for version in (drink, *drink["versions"].values()):
            version.pop("_exact", None)
    notice = _notice(ignored, owned, len(using), bool(extra))
    if mode == "own":
        notice = " ".join(filter(None, [notice, _own_notice(owned, len(found))]))
    return {
        "total": len(found), "ready": sum(d["ready"] for d in found), "spirits": sorted(spirits),
        "notice": notice, "results": found[offset:offset + limit],
    }
